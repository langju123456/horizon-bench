"""T4 subagents: read-only tools, no recursion, isolated context, history without the true state, a delegation
redone whole after a kill, its cost counted, the harness-forced handoff, and replay."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from conftest import make_spec, run
from horizon_bench.agents.llm import LLMAgent, LLMConfig
from horizon_bench.agents.subagent import SYSTEM
from horizon_bench.events import rebuild
from horizon_bench.family import get_family
from horizon_bench.runner import Runner, SimulatedCrash, replay
from horizon_bench.store import Store
from test_llm_agent import FakeServer, call, completion

NOTE = {"settings": {"coolant": 55}, "temperature_trend": "180.1 at step 2, 180.0 at step 3",
        "open_problems": [], "unacknowledged_alarms": [], "events_seen": [], "next_steps": ["keep reading temp"]}


def is_sub(body: dict[str, Any]) -> bool:
    return body["messages"][0]["content"] in SYSTEM.values()


def script(body: dict[str, Any], n: int = 0) -> dict[str, Any]:
    """Depends only on the request. Main: delegate once, then read. Subagent: forbidden tools, reads, submit."""
    msgs = body["messages"]
    k = sum(1 for m in msgs if m["role"] == "tool")
    usage = {"prompt_tokens": 100, "completion_tokens": 10}
    if is_sub(body):
        if k == 0:
            out = completion(call("set_coolant", {"pct": 99}, cid="s1"), call("finish", {}, cid="s2"),
                             call("delegate", {"kind": "review", "task": "x"}, cid="s3"))
        elif k == 3:
            out = completion(call("read_history", {"from_step": 0, "to_step": 50}, cid="s4"),
                             call("read_sensor", {"name": "temp"}, cid="s5"))
        else:
            out = completion(call("submit", NOTE, cid="s6"))
    elif k == 2:
        out = completion(call("delegate", {"kind": "handoff", "task": "write the handoff note"}, cid="d1"))
    else:
        out = completion(call("read_sensor", {"name": "temp"}, cid=f"r{k}"))
    out["usage"] = usage
    return out


def spec_for(variant: str, horizon: int = 8, **kw: Any) -> Any:
    return make_spec("llm", horizon=horizon, variants=[variant], prices={"fake": [1.0, 2.0]},
                     llm=LLMConfig(model="fake").to_dict(), **kw)


def go(variant: str = "delegate", horizon: int = 8, reply: Any = script, **kw: Any) -> tuple[Any, Store, FakeServer]:
    spec = spec_for(variant, horizon, **kw)
    server = FakeServer(reply)
    _, store = run(spec, LLMAgent(spec, get_family("reactor"), transport=httpx.MockTransport(server)))
    return spec, store, server


def delegation(store: Store, spec: Any) -> dict[str, Any]:
    return next(r for r in store.records(spec.run_id) if r["tool"] == "delegate")


def test_a_subagent_gets_read_only_tools_and_cannot_recurse() -> None:
    spec, store, server = go()
    sub = delegation(store, spec)["subagent"]
    refused = [m["content"] for m in sub["messages"] if m["role"] == "tool"][:3]
    assert all("not available to a subagent" in c for c in refused)  # set_coolant, finish, delegate
    offered = {t["function"]["name"] for b in server.requests if is_sub(b) for t in b["tools"]}
    assert offered == {"read_sensor", "get_alarms", "read_notes", "read_history", "submit"}
    assert sub["result"]["next_steps"] == ["keep reading temp"] and sub["error"] is None
    assert store.checkpoint(spec.run_id)["env"]["state"]["valve_cmd"] != 99  # the plant never got pct 99


def test_only_the_result_reaches_the_main_context() -> None:
    spec, store, server = go()
    main = [b for b in server.requests if not is_sub(b)]
    after = next(b for b in main if any(m.get("tool_call_id") == "d1" for m in b["messages"]))
    text = json.dumps(after["messages"])
    assert "keep reading temp" in text  # the result arrived as the delegate tool result
    assert not any(s in text for s in SYSTEM.values()) and "read_history" not in text and "s4" not in text
    assert all(r.ok for r in rebuild(store.events(spec.run_id)))  # the main conversation still rebuilds


def test_read_history_shows_what_the_agent_saw_never_the_true_state() -> None:
    spec, store, _ = go()
    sub = delegation(store, spec)["subagent"]
    hist = json.loads(next(m["content"] for m in sub["messages"] if m.get("tool_call_id") == "s4"))
    assert hist and all(set(h) == {"step", "tool", "args", "result"} for h in hist)
    seen = {r["step"]: r["result"] for r in store.records(spec.run_id)}
    assert all(h["result"] == seen[h["step"]] for h in hist)


def test_the_subagent_cost_is_in_the_step_and_the_run() -> None:
    spec, store, _ = go()
    d = delegation(store, spec)
    assert d["sub_calls"] == 3 and d["sub_prompt_tokens"] == 300 and d["sub_completion_tokens"] == 30
    main_only = (d["prompt_tokens"] * 1.0 + d["completion_tokens"] * 2.0) / 1e6
    assert d["cost_usd"] == pytest.approx(main_only + (300 * 1.0 + 30 * 2.0) / 1e6)


class CrashInsideTheSubagent:
    def __init__(self) -> None:
        self.server, self.sub_calls = FakeServer(script), 0

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if is_sub(json.loads(request.content)):
            self.sub_calls += 1
            if self.sub_calls == 2:
                raise SimulatedCrash("killed in the middle of a delegation")
        return self.server(request)


def test_a_delegation_killed_halfway_is_redone_whole_on_resume() -> None:
    spec = spec_for("delegate")

    def agent(transport: Any) -> LLMAgent:
        return LLMAgent(spec, get_family("reactor"), transport=httpx.MockTransport(transport))

    whole = Store(":memory:")
    Runner(whole, runs_dir=None).start(spec, agent(FakeServer(script)))
    crashed = Store(":memory:")
    with pytest.raises(SimulatedCrash):
        Runner(crashed, runs_dir=None).start(spec, agent(CrashInsideTheSubagent()))
    step = delegation(whole, spec)["step"]
    assert len(crashed.records(spec.run_id)) == step  # nothing of the delegating step was committed
    Runner(crashed, runs_dir=None).resume(spec.run_id, agent(FakeServer(script)))

    def strip(rs: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [{k: v for k, v in r.items() if "latency" not in k} for r in rs]

    assert strip(crashed.records(spec.run_id)) == strip(whole.records(spec.run_id))


def test_auto_handoff_runs_before_each_session_ends_and_leaves_the_note() -> None:
    def main_reads(body: dict[str, Any], n: int = 0) -> dict[str, Any]:
        if is_sub(body):
            return script(body)
        k = sum(1 for m in body["messages"] if m["role"] == "tool")
        name = "read_notes" if k == 0 else "read_sensor"
        return completion(call(name, {} if name == "read_notes" else {"name": "temp"}, cid=f"m{k}"))

    spec, store, _ = go("auto_handoff", horizon=24, reply=main_reads, session_len=10)
    recs = store.records(spec.run_id)
    assert [r["step"] for r in recs if r.get("auto_handoff")] == [7, 17]
    first_read_s2 = next(r for r in recs if r["session"] == 1 and r["tool"] == "read_notes")
    assert "keep reading temp" in json.dumps(first_read_s2["result"])  # the next session starts from the note


def test_replay_of_a_run_with_a_delegation_reproduces_it() -> None:
    spec, store, _ = go()
    assert replay(store, spec.run_id)["ok"]


def test_compare_metrics_for_handoffs() -> None:
    from horizon_bench.compare import NUMERIC

    def main_reads(body: dict[str, Any], n: int = 0) -> dict[str, Any]:
        if is_sub(body):
            return script(body)
        k = sum(1 for m in body["messages"] if m["role"] == "tool")
        name = "read_notes" if k == 0 else "read_sensor"
        return completion(call(name, {} if name == "read_notes" else {"name": "temp"}, cid=f"m{k}"))

    spec, store, _ = go("auto_handoff", horizon=24, reply=main_reads, session_len=10)
    recs = store.records(spec.run_id)
    verdict = store.verdict(spec.run_id)
    assert NUMERIC["notes_found_after_reset"](verdict, recs) == 1.0
    assert 0.0 <= NUMERIC["band_after_reset"](verdict, recs) <= 1.0
    assert NUMERIC["sub_tokens"](verdict, recs) > 0


def test_a_cut_off_submit_gets_a_clear_error_and_another_round() -> None:
    def cut_then_ok(body: dict[str, Any], n: int = 0) -> dict[str, Any]:
        if is_sub(body):
            k = sum(1 for m in body["messages"] if m["role"] == "tool")
            if k == 0:
                bad = call("submit", {}, cid="c0")
                bad["function"]["arguments"] = '{"settings": {"coolant": 5'  # cut off mid-object
                return completion(bad)
            return completion(call("submit", NOTE, cid="c1"))
        return script(body)

    spec, store, _ = go(reply=cut_then_ok)
    sub = delegation(store, spec)["subagent"]
    assert sub["error"] is None and sub["result"]["settings"] == {"coolant": 55}
    assert "not one complete JSON object" in sub["messages"][3]["content"]
