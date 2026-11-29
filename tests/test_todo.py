"""The task list (variants todo / todo_noremind): validation, where the list lives, how it comes back into the
conversation after a reset or a trim, the reminder, crash and resume, and no change at all when it is off."""

from __future__ import annotations

from typing import Any

import httpx
import pytest

from conftest import ScriptPolicy, make_spec, run
from horizon_bench.agents.base import Action, Observation
from horizon_bench.agents.llm import LLMAgent, LLMConfig
from horizon_bench.env.reactor_tools import ReactorToolBox
from horizon_bench.events import rebuild
from horizon_bench.family import get_family
from horizon_bench.runner import Runner, SimulatedCrash
from horizon_bench.store import Store
from horizon_bench.tools import TODO_REMIND_AFTER
from test_llm_agent import FakeServer, call, completion

PLAN = [{"id": "alarms", "content": "acknowledge every alarm", "status": "in_progress"},
        {"id": "report", "content": "submit the shift report with finish", "status": "pending"}]


def toolbox(mode: str, variants: tuple[str, ...] = ("todo",)) -> ReactorToolBox:
    family = get_family("reactor")
    return ReactorToolBox(family.make_env(0, 60), mode, variants)  # type: ignore[arg-type]


@pytest.mark.parametrize("mode", ["bare", "rich"])
def test_todo_write_validates_and_reports_errors_in_the_tool_format(mode: str) -> None:
    tb = toolbox(mode)
    two_active = [{**PLAN[0]}, {**PLAN[1], "status": "in_progress"}]
    too_many = [{"id": str(i), "content": "x", "status": "pending"} for i in range(21)]
    dup = [PLAN[0], {**PLAN[1], "id": "alarms"}]
    for items in (two_active, too_many, dup):
        out = tb.execute("todo_write", {"items": items})
        assert out.invalid_args
        if mode == "bare":
            assert isinstance(out.result, str) and out.result.startswith("ERROR")
        else:
            assert out.result["ok"] is False and out.result["error"]
    assert tb.todo == []  # a rejected write changes nothing
    ok = tb.execute("todo_write", {"items": PLAN})
    assert not ok.invalid_args
    assert tb.execute("todo_read", {}).result == (PLAN if mode == "bare" else {**ok.result, "value": PLAN})


def test_the_list_is_harness_state_in_the_checkpoint() -> None:
    tb = toolbox("rich")
    tb.execute("todo_write", {"items": PLAN})
    again = toolbox("rich")
    again.load(tb.to_dict())
    assert again.todo == PLAN and again.harness_view() == {"todo": PLAN}


def test_off_means_no_tool_no_state_and_no_call() -> None:
    names = {s["function"]["name"] for s in ReactorToolBox.specs()}
    assert not names & {"todo_write", "todo_read"}
    assert {"todo_write", "todo_read"} <= {s["function"]["name"] for s in ReactorToolBox.specs(["todo"])}
    tb = toolbox("rich", ())
    assert "todo" not in tb.to_dict() and tb.harness_view() == {} and tb.notices(30) == []
    out = tb.execute("todo_write", {"items": PLAN})
    assert out.invalid_args and "unknown tool" in out.result["error"]


class Recorder(ScriptPolicy):
    """A scripted policy that keeps what the harness showed it."""

    def __init__(self, calls: list[tuple[str | None, Any]]) -> None:
        super().__init__(calls)
        self.seen: dict[int, Observation] = {}

    def act(self, obs: Observation) -> Action:
        self.seen[obs.step] = obs
        return super().act(obs)


@pytest.mark.parametrize("variant", ["todo", "todo_noremind"])
def test_reminder_after_n_quiet_steps_only_with_todo(variant: str) -> None:
    policy = Recorder([("todo_write", {"items": PLAN}), ("read_sensor", {"name": "temp"})])
    run(make_spec("llm", horizon=2 * TODO_REMIND_AFTER + 3, variants=[variant]), policy)
    reminded = [t for t, o in policy.seen.items() if any(w.startswith("REMINDER") for w in o.warnings)]
    # written at step 0; reminded after steps 15 and 30, so the observations at 16 and 31 carry it
    assert reminded == ([TODO_REMIND_AFTER + 1, 2 * TODO_REMIND_AFTER + 1] if variant == "todo" else [])
    assert policy.seen[5].harness == {"todo": PLAN}


def writes_a_plan_then_reads(body: dict[str, Any], n: int) -> dict[str, Any]:  # depends only on the conversation
    msgs = body["messages"]
    k = sum(1 for m in msgs if m["role"] == "tool")
    if "Session 1 of" in msgs[1]["content"] and k == 0:
        return completion(call("todo_write", {"items": PLAN}, cid="plan"))
    name, args = [("read_sensor", {"name": "temp"}), ("get_alarms", {}), ("read_sensor", {"name": "pressure"})][k % 3]
    return completion(call(name, args, cid=f"r{k}"))


def llm_spec(**cfg: Any) -> Any:
    return make_spec("llm", horizon=30, session_len=12, variants=["todo"],
                     llm=LLMConfig(model="fake", **cfg).to_dict())


def test_after_a_session_reset_the_list_comes_back_without_a_step() -> None:
    spec = llm_spec()
    server = FakeServer(writes_a_plan_then_reads)
    _, store = run(spec, LLMAgent(spec, get_family("reactor"), transport=httpx.MockTransport(server)))
    first_of_session_2 = next(r for r in server.requests if "Session 2 of 3" in r["messages"][1]["content"])
    msgs = first_of_session_2["messages"]
    assert msgs[0]["role"] == "system" and "task list" not in msgs[0]["content"]  # the prompt prefix is untouched
    assert msgs[2]["role"] == "user" and "kept by the harness" in msgs[2]["content"]
    assert "[in_progress] alarms: acknowledge every alarm" in msgs[2]["content"]
    assert len(store.records(spec.run_id)) == 30  # the injection took no step
    assert all(r.ok for r in rebuild(store.events(spec.run_id)))


def test_after_a_trim_the_note_carries_the_list() -> None:
    spec = llm_spec(context_budget_tokens=2200, keep_last_messages=6)
    server = FakeServer(writes_a_plan_then_reads)
    _, store = run(spec, LLMAgent(spec, get_family("reactor"), transport=httpx.MockTransport(server)))
    trims = [e for _, e in store.events(spec.run_id) if e["kind"] == "trim"]
    assert trims and all("[pending] report: submit the shift report" in e["note"]["content"] for e in trims)


def test_a_killed_run_resumes_with_the_same_list_and_requests() -> None:
    spec = llm_spec(context_budget_tokens=2200, keep_last_messages=6)

    def agent() -> LLMAgent:
        server = FakeServer(writes_a_plan_then_reads)
        return LLMAgent(spec, get_family("reactor"), transport=httpx.MockTransport(server))

    whole = Store(":memory:")
    Runner(whole, runs_dir=None).start(spec, agent())
    crashed = Store(":memory:")
    with pytest.raises(SimulatedCrash):
        Runner(crashed, runs_dir=None).start(spec, agent(), crash_after=13)
    Runner(crashed, runs_dir=None).resume(spec.run_id, agent())
    a, b = crashed.checkpoint(spec.run_id), whole.checkpoint(spec.run_id)
    assert a["tools"] == b["tools"] and a["env"] == b["env"]  # (policy state differs only in measured latency)
    assert crashed.events(spec.run_id) == whole.events(spec.run_id)
    assert crashed.checkpoint(spec.run_id)["tools"]["todo"]["items"] == PLAN


def test_with_the_list_off_the_requests_and_checkpoints_keep_their_shape() -> None:
    spec = make_spec("llm", horizon=30, session_len=12, llm=LLMConfig(model="fake").to_dict())
    server = FakeServer(writes_a_plan_then_reads)
    _, store = run(spec, LLMAgent(spec, get_family("reactor"), transport=httpx.MockTransport(server)))
    assert {t["function"]["name"] for t in server.requests[0]["tools"]} == set(ReactorToolBox.names())
    cp = store.checkpoint(spec.run_id)
    assert "todo" not in cp["tools"] and "todo_inject" not in cp["policy"]
