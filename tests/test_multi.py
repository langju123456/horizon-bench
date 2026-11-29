"""T5 two agents: schedule, role permissions both ways, exactly-once message delivery across crashes, tokens per
role, and both conversations rebuilding from the event log."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from conftest import make_spec
from horizon_bench.agents.multi import MultiAgentPolicy, schedule
from horizon_bench.compare import NUMERIC
from horizon_bench.events import rebuild
from horizon_bench.family import get_family
from horizon_bench.runner import Runner, SimulatedCrash
from horizon_bench.store import Store
from test_llm_agent import FakeServer, call, completion


def role_of(body: dict[str, Any]) -> str:
    return "controller" if "YOUR ROLE: CONTROLLER" in body["messages"][0]["content"] else "supervisor"


def script(body: dict[str, Any], n: int = 0) -> dict[str, Any]:
    """Depends only on the request. The controller messages the supervisor once, tries get_alarms once, then reads.
    The supervisor tries set_coolant once, then reads alarms."""
    k = sum(1 for m in body["messages"] if m["role"] == "tool")
    usage = {"prompt_tokens": 50, "completion_tokens": 5}
    if role_of(body) == "controller":
        if k == 0 and "Session 1 of" in body["messages"][1]["content"]:
            out = completion(call("send_message", {"to": "supervisor", "text": "feed looks low"}, cid="c0"))
        elif k == 1:
            out = completion(call("get_alarms", {}, cid="c1"))
        else:
            out = completion(call("read_sensor", {"name": "temp"}, cid=f"c{k}"))
    elif k == 0:
        out = completion(call("set_coolant", {"pct": 70}, cid="s0"))
    else:
        out = completion(call("get_alarms", {}, cid=f"s{k}"))
    out["usage"] = usage
    return out


def spec() -> Any:
    return make_spec("llm", horizon=16, session_len=100, variants=["split"], llm={"model": "fake"})


def policy(transport: Any) -> MultiAgentPolicy:
    return MultiAgentPolicy(spec(), get_family("reactor"), transport=httpx.MockTransport(transport))


def test_schedule() -> None:
    who = [schedule(t, 4, 40, 60) for t in range(60)]
    assert [t for t, r in enumerate(who) if r == "supervisor"] == [
        3, 7, 11, 15, 19, 23, 27, 31, 35, 37, 38, 39, 43, 47, 51, 55, 57, 58, 59]
    assert schedule(7, 8, 40, 60) == "supervisor" and schedule(3, 8, 40, 60) == "controller"


def run_whole() -> Store:
    store = Store(":memory:")
    Runner(store, runs_dir=None).start(spec(), policy(FakeServer(script)))
    return store


def test_each_role_is_refused_the_other_roles_tools() -> None:
    recs = run_whole().records(spec().run_id)
    by = {(r["role"], r["tool"]): r for r in recs if r.get("role")}
    assert by[("controller", "get_alarms")]["flags"]["invalid_args"]
    assert "the controller may not call get_alarms" in json.dumps(by[("controller", "get_alarms")]["result"])
    assert by[("supervisor", "set_coolant")]["flags"]["invalid_args"]
    assert [r["role"] for r in recs[:4]] == ["controller", "controller", "controller", "supervisor"]


def supervisor_messages(store: Store) -> str:
    cp = store.checkpoint(spec().run_id)
    return json.dumps(cp["policy"]["roles"]["supervisor"]["messages"])


def test_a_message_is_delivered_once_with_or_without_a_crash() -> None:
    whole = run_whole()
    assert supervisor_messages(whole).count("#1 (step 0): feed looks low") == 1

    class CrashAtFirstSupervisorCall:  # killed inside the step that delivers the message, before it commits
        def __init__(self) -> None:
            self.server, self.done = FakeServer(script), False

        def __call__(self, request: httpx.Request) -> httpx.Response:
            if not self.done and role_of(json.loads(request.content)) == "supervisor":
                self.done = True
                raise SimulatedCrash("killed while delivering")
            return self.server(request)

    for crash in ("inside", "after"):
        store = Store(":memory:")
        with pytest.raises(SimulatedCrash):
            if crash == "inside":
                Runner(store, runs_dir=None).start(spec(), policy(CrashAtFirstSupervisorCall()))
            else:  # killed right after the delivering step (3) committed
                Runner(store, runs_dir=None).start(spec(), policy(FakeServer(script)), crash_after=3)
        Runner(store, runs_dir=None).resume(spec().run_id, policy(FakeServer(script)))
        assert supervisor_messages(store).count("#1 (step 0): feed looks low") == 1, crash
        assert store.checkpoint(spec().run_id)["policy"]["delivered"]["supervisor"] == 1


def test_tokens_per_role_add_up_and_both_conversations_rebuild() -> None:
    store = run_whole()
    recs = store.records(spec().run_id)
    verdict = store.verdict(spec().run_id)
    c, s = NUMERIC["tokens_controller"](verdict, recs), NUMERIC["tokens_supervisor"](verdict, recs)
    assert c > 0 and s > 0 and c + s == sum(r["prompt_tokens"] + r["completion_tokens"] for r in recs)
    rebuilt = rebuild(store.events(spec().run_id))
    assert rebuilt and all(r.ok for r in rebuilt)
    assert len(rebuilt) == sum(1 for r in recs if r["llm_call"])
