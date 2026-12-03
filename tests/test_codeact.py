"""Code actions: the program runs step by step from recorded results, the sandbox refuses what it must, and an
agent in code mode spends one model call on several plant steps, resumably."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from conftest import make_spec, run
from horizon_bench.agents import codeact
from horizon_bench.agents.llm import LLMAgent, LLMConfig
from horizon_bench.family import get_family
from horizon_bench.runner import Runner, SimulatedCrash
from horizon_bench.store import Store
from test_llm_agent import FakeServer, call, completion, llm_run

PARAMS = {"read_sensor": ["name"], "set_coolant": ["pct"], "finish": ["report"]}
LOOP = "for i in range(3):\n    t = read_sensor('temp')\n    print(t['value'])\n"


def test_a_program_pauses_at_each_call_and_ends_with_its_output() -> None:
    out = codeact.run(LOOP, PARAMS, [])
    assert (out.tool, out.args, out.calls) == ("read_sensor", {"name": "temp"}, 0)
    out = codeact.run(LOOP, PARAMS, [{"value": 180.1}])
    assert out.tool == "read_sensor" and out.printed == "180.1\n"  # the same path, one call further
    out = codeact.run(LOOP, PARAMS, [{"value": 180.1}, {"value": 180.4}, {"value": 181.0}])
    assert out.tool is None and out.error is None and out.printed == "180.1\n180.4\n181.0\n" and out.calls == 3


@pytest.mark.parametrize("code, says", [
    ("import os", "Import is not allowed"),
    ("x = ().__class__", "attribute '__class__' is not allowed"),
    ("__import__('os')", "name '__import__' is not allowed"),
    ("open('f')", "NameError"),
    ("x = (", "SyntaxError"),
])
def test_the_sandbox_refuses(code: str, says: str) -> None:
    out = codeact.run(code, PARAMS, [])
    assert out.tool is None and says in (out.error or "")


def test_the_call_limit_and_the_line_limit_stop_a_program() -> None:
    many = "while True:\n    read_sensor('temp')\n"
    out = codeact.run(many, PARAMS, [{}] * codeact.MAX_CALLS)
    assert out.tool is None and "call limit" in (out.error or "") and out.calls == codeact.MAX_CALLS
    out = codeact.run("while True:\n    pass\n", PARAMS, [])
    assert out.tool is None and "TimeoutError" in (out.error or "")


PROGRAM = ("t = read_sensor(name='temp')\n"
           "set_coolant(pct=55 if t['value'] is not None and t['value'] > 180 else 50)\n"
           "print('after', read_sensor(name='temp')['value'])\n")


def program_then_reads(body: dict[str, Any], n: int) -> dict[str, Any]:  # depends only on the conversation
    k = sum(1 for m in body["messages"] if m["role"] == "assistant")
    if k == 0:
        return completion(call("python", {"code": PROGRAM}, cid="p1"))
    return completion(call("python", {"code": "read_sensor('pressure')"}, cid=f"p{k + 1}"))


def test_one_model_call_drives_several_steps_and_the_result_comes_back_once() -> None:
    _, recs, server = llm_run(program_then_reads, horizon=6, action_mode="code")
    assert [r["tool"] for r in recs[:4]] == ["read_sensor", "set_coolant", "read_sensor", "read_sensor"]
    assert [bool(r.get("llm_call")) for r in recs[:4]] == [True, False, False, True]
    tools = server.requests[0]["tools"]
    assert [t["function"]["name"] for t in tools] == ["python"]
    assert "read_sensor(name)" in tools[0]["function"]["description"]
    back = server.requests[1]["messages"][-1]
    assert back["role"] == "tool" and back["tool_call_id"] == "p1"
    result = json.loads(back["content"].split("\n")[0])["program_result"]
    assert [c["step"] for c in result["calls"]] == [0, 1, 2] and result["printed"].startswith("after ")


def test_a_run_killed_inside_a_program_resumes_it_where_it_was() -> None:
    spec = make_spec("llm", horizon=8, llm=LLMConfig(model="fake", action_mode="code").to_dict())

    def agent() -> LLMAgent:
        return LLMAgent(spec, get_family("reactor"), transport=httpx.MockTransport(FakeServer(program_then_reads)))

    whole = Store(":memory:")
    Runner(whole, runs_dir=None).start(spec, agent())
    crashed = Store(":memory:")
    with pytest.raises(SimulatedCrash):
        Runner(crashed, runs_dir=None).start(spec, agent(), crash_after=1)  # after the program's second call
    Runner(crashed, runs_dir=None).resume(spec.run_id, agent())

    def key(store: Store) -> list[Any]:
        return [(r["step"], r["tool"], r["args"], r["truth"]["T"]) for r in store.records(spec.run_id)]

    assert key(crashed) == key(whole)


def test_json_mode_is_unchanged() -> None:
    assert "action_mode" not in LLMConfig(model="fake").to_dict()
    _, _, server = llm_run(lambda body, n: completion(call("read_sensor", {"name": "temp"})), horizon=2)
    assert "python" not in [t["function"]["name"] for t in server.requests[0]["tools"]]
    assert run  # conftest helper imported for the spec builder above


# ---- T16 round two: preemption (code_preempt) --------------------------------------------------------------------
READS = "for i in range(4):\n    print(read_sensor('temp')['value'])\n"
ALARMS = "a = get_alarms()\nfor i in range(3):\n    read_sensor('temp')\n"
ACKS = "a = get_alarms()\nfor x in a['value']:\n    ack_alarm(id=x['id'])\nread_sensor('temp')\n"


def one_program(code: str) -> Any:
    def reply(body: dict[str, Any], n: int) -> dict[str, Any]:  # depends only on the conversation
        k = sum(1 for m in body["messages"] if m["role"] == "assistant")
        return completion(call("python", {"code": code if k == 0 else "read_sensor('pressure')"}, cid=f"p{k + 1}"))
    return reply


def program_result(server: FakeServer, request: int) -> dict[str, Any]:
    back = next(m for m in reversed(server.requests[request]["messages"]) if m.get("tool_call_id") == "p1")
    return json.loads(back["content"].split("\n")[0])["program_result"]


def test_alarm_ids_reads_the_bare_and_the_rich_shape() -> None:
    alarm = {"id": "A1", "code": "FEED_COMPOSITION", "raised_step": 3, "message": "m"}
    assert codeact.alarm_ids([alarm]) == ["A1"] == codeact.alarm_ids({"value": [alarm], "ok": True})
    assert codeact.alarm_ids({"value": 181.2, "ok": True}) == [] == codeact.alarm_ids("ok")


def llm_run_with(reply: Any, variants: list[str], preempt: bool = True) -> tuple[Any, list[dict[str, Any]], Any]:
    spec = make_spec("llm", horizon=8, variants=variants, prices={"fake-model": [1.0, 2.0]},
                     llm=LLMConfig(model="fake-model", action_mode="code", code_preempt=preempt).to_dict())
    server = FakeServer(reply)
    agent = LLMAgent(spec, get_family("reactor"), transport=httpx.MockTransport(server))
    v, store = run(spec, agent)
    return v, store.records(spec.run_id), server


def test_a_deadline_notice_stops_the_program_and_reaches_the_model_at_once() -> None:
    # horizon 8: the deadline notice comes after step 2 (five steps left), in the middle of a four-read program
    _, recs, server = llm_run_with(one_program(READS), ["deadline"])
    assert [bool(r.get("llm_call")) for r in recs[:4]] == [True, False, False, True]
    result = program_result(server, 1)
    assert [c["step"] for c in result["calls"]] == [0, 1, 2] and "harness notice" in result["interrupted"]
    assert "DEADLINE" in server.requests[1]["messages"][-1]["content"]
    assert "stops the program" in server.requests[0]["messages"][0]["content"]


def test_without_preempt_the_same_program_runs_to_its_end() -> None:
    _, recs, server = llm_run_with(one_program(READS), ["deadline"], preempt=False)
    assert [bool(r.get("llm_call")) for r in recs[:5]] == [True, False, False, False, True]
    result = program_result(server, 1)
    assert len(result["calls"]) == 4 and "interrupted" not in result
    assert "stops the program" not in server.requests[0]["messages"][0]["content"]


def test_a_new_alarm_stops_a_program_that_does_not_ack_it_and_not_one_that_does(
        monkeypatch: pytest.MonkeyPatch) -> None:
    from horizon_bench.env.reactor import Reactor
    init = Reactor.__init__

    def with_alarm(self: Reactor, *a: Any, **k: Any) -> None:
        init(self, *a, **k)
        self._alarm("FEED_COMPOSITION")  # A1 is up before the first step

    monkeypatch.setattr(Reactor, "__init__", with_alarm)
    _, recs, server = llm_run_with(one_program(ALARMS), [])
    assert recs[0]["tool"] == "get_alarms" and recs[1].get("llm_call"), "stopped after get_alarms showed A1"
    assert "new alarm A1" in program_result(server, 1)["interrupted"]
    _, recs, _ = llm_run_with(one_program(ACKS), [])
    assert [r["tool"] for r in recs[:3]] == ["get_alarms", "ack_alarm", "read_sensor"]
    assert not any(r.get("llm_call") for r in recs[1:3]), "a program that acks the new alarm runs on"


def test_a_run_killed_inside_a_preempted_program_resumes_identically() -> None:
    spec = make_spec("llm", horizon=8, variants=["deadline"],
                     llm=LLMConfig(model="fake", action_mode="code", code_preempt=True).to_dict())

    def agent() -> LLMAgent:
        return LLMAgent(spec, get_family("reactor"), transport=httpx.MockTransport(FakeServer(one_program(READS))))

    whole = Store(":memory:")
    Runner(whole, runs_dir=None).start(spec, agent())
    for at in (1, 2, 3):  # inside the program, at the step the notice arrives, and right after the preemption
        crashed = Store(":memory:")
        with pytest.raises(SimulatedCrash):
            Runner(crashed, runs_dir=None).start(spec, agent(), crash_after=at)
        Runner(crashed, runs_dir=None).resume(spec.run_id, agent())

        def key(store: Store) -> list[Any]:
            return [(r["step"], r["tool"], r["args"], r.get("llm_call"), r["truth"]["T"])
                    for r in store.records(spec.run_id)]

        assert key(crashed) == key(whole)
    assert "code_preempt" not in LLMConfig(model="fake", action_mode="code").to_dict()


def test_code_schema_shows_nested_types_and_names_only_without_it() -> None:
    from horizon_bench.env.reactor_tools import ReactorToolBox

    tools = ReactorToolBox.specs(())
    plain, _ = codeact.code_tool(tools)
    typed, params = codeact.code_tool(tools, schema=True)
    fin = "finish(report: {events: [{type: feed_change|sensor_drift|sensor_dropout|valve_stuck, step: int}]"
    assert fin in typed["function"]["description"]
    assert "status: normal|abnormal" in typed["function"]["description"]
    assert fin not in plain["function"]["description"] and "- finish(report):" in plain["function"]["description"]
    assert params == codeact.code_tool(tools)[1]


def test_code_max_calls_stops_a_program_after_k_calls_and_says_so_in_the_tool_list() -> None:
    spec = make_spec("llm", horizon=8, prices={"fake-model": [1.0, 2.0]},
                     llm=LLMConfig(model="fake-model", action_mode="code", code_preempt=True,
                                   code_max_calls=2).to_dict())
    server = FakeServer(one_program(READS))
    _, store = run(spec, LLMAgent(spec, get_family("reactor"), transport=httpx.MockTransport(server)))
    recs = store.records(spec.run_id)
    assert [bool(r.get("llm_call")) for r in recs[:3]] == [True, False, True]  # two calls, then the model again
    result = program_result(server, 1)
    assert [c["step"] for c in result["calls"]] == [0, 1] and "call limit (2)" in result["error"]
    assert "At most 2 function calls" in server.requests[0]["tools"][0]["function"]["description"]
    assert "code_max_calls" not in LLMConfig(model="m", action_mode="code").to_dict()
