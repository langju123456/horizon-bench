"""Context compaction modes: micro keeps the message sequence valid, summary writes a validated summary or falls
back to the window, both rebuild from the event log, and a run killed inside a compaction redoes it on resume."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from conftest import make_spec, run
from horizon_bench.agents.base import AUTO_SUMMARY_NOTE
from horizon_bench.agents.llm import LLMAgent, LLMConfig
from horizon_bench.compaction import PLACEHOLDER_MARK, SUMMARY_SYSTEM
from horizon_bench.events import rebuild
from horizon_bench.family import get_family
from horizon_bench.runner import Runner, SimulatedCrash
from horizon_bench.store import Store
from test_llm_agent import FakeServer, call, completion

GOOD_SUMMARY = {"settings": {"set_coolant": 55}, "open_problems": [{"what": "temperature drifting up",
                "since_step": 4}], "unacknowledged_alarms": [], "events_seen": [{"what": "feed surge", "step": 6}],
                "notes_written": []}


def is_summary(body: dict[str, Any]) -> bool:
    return body["messages"][0]["content"] == SUMMARY_SYSTEM


def operator(body: dict[str, Any], n: int = 0, summary: Any = GOOD_SUMMARY) -> dict[str, Any]:
    """Depends only on the request: two parallel calls per reply, or the summary reply."""
    if is_summary(body):
        text = summary if isinstance(summary, str) else json.dumps(summary)
        return {"choices": [{"message": {"role": "assistant", "content": text}}],
                "usage": {"prompt_tokens": 400, "completion_tokens": 80}}
    k = sum(1 for m in body["messages"] if m["role"] == "tool")
    return completion(call("read_sensor", {"name": "temp"}, cid=f"a{k}"),
                      call("set_coolant", {"pct": 50 + k % 7}, cid=f"b{k}"))


def go(mode: str, budget: int, reply: Any = operator, horizon: int = 40, **cfg: Any) -> tuple[Any, Store, FakeServer]:
    spec = make_spec("llm", horizon=horizon, session_len=100, prices={"fake": [1.0, 2.0]},
                     llm=LLMConfig(model="fake", compaction=mode, context_budget_tokens=budget, **cfg).to_dict())
    server = FakeServer(reply)
    _, store = run(spec, LLMAgent(spec, get_family("reactor"), transport=httpx.MockTransport(server)))
    return spec, store, server


def assert_valid_sequence(messages: list[dict[str, Any]]) -> None:
    """Every tool message answers a call of the assistant message that opens its block."""
    open_ids: set[str] = set()
    for m in messages:
        if m["role"] == "assistant":
            open_ids = {c["id"] for c in m.get("tool_calls") or []}
        elif m["role"] == "tool":
            assert m["tool_call_id"] in open_ids, f"orphaned tool message {m['tool_call_id']}"
            open_ids.discard(m["tool_call_id"])
        else:
            open_ids = set()


def test_micro_replaces_old_results_in_place_and_keeps_every_call_paired() -> None:
    # keep 3 tool results with two calls per reply: the boundary falls inside a pair of parallel calls
    spec, store, server = go("micro", 4500, micro_keep_tool_results=3)
    compacted = [b for b in server.requests if any(PLACEHOLDER_MARK in str(m.get("content")) for m in b["messages"])]
    assert compacted, "the budget was meant to force micro compaction"
    for body in server.requests:
        assert_valid_sequence(body["messages"])
        tools = [m for m in body["messages"] if m["role"] == "tool"]
        assert all(PLACEHOLDER_MARK not in m["content"] for m in tools[-3:])  # the newest three kept their text
    first = next(m for m in compacted[0]["messages"] if m["role"] == "tool")
    assert first["content"].startswith("[step 0 read_sensor result omitted")
    records = store.records(spec.run_id)
    assert not [r for r in records if r["note"] == AUTO_SUMMARY_NOTE]  # micro alone fit: no step spent
    assert any(r.get("compaction") == "micro" for r in records)
    assert all(r.ok for r in rebuild(store.events(spec.run_id)))


def test_micro_falls_back_to_the_window_when_placeholders_are_not_enough() -> None:
    spec, store, server = go("micro", 1900, micro_keep_tool_results=2, keep_last_messages=6)
    assert [r for r in store.records(spec.run_id) if r["note"] == AUTO_SUMMARY_NOTE]
    for body in server.requests:
        assert_valid_sequence(body["messages"])
    assert all(r.ok for r in rebuild(store.events(spec.run_id)))


def test_a_valid_summary_replaces_the_dropped_part_and_its_call_is_paid_for() -> None:
    spec, store, server = go("summary", 2600, keep_last_messages=6)
    steps = [r for r in store.records(spec.run_id) if r.get("compaction") == "summary"]
    assert steps and all(r["llm_call"] and r["cost_usd"] > 0 and "compaction_error" not in r for r in steps)
    assert all(r["args"]["key"] == "context_summary" and json.loads(r["args"]["text"])["events_seen"] for r in steps)
    after = next(b for b in server.requests if not is_summary(b) and "replaced by this summary" in
                 b["messages"][1]["content"])
    assert '"since_step":4' in after["messages"][1]["content"]
    rebuilt = rebuild(store.events(spec.run_id))
    assert all(r.ok for r in rebuilt) and {r.kind for r in rebuilt} == {"conversation", "summary"}
    calls = [r for r in store.records(spec.run_id) if r["llm_call"]]
    assert len(rebuilt) == len(calls)


@pytest.mark.parametrize("bad", ["no json here", json.dumps({"settings": [1, 2]})])
def test_an_invalid_summary_falls_back_to_the_window_and_says_why(bad: str) -> None:
    spec, store, _ = go("summary", 2600, reply=lambda body, n: operator(body, n, bad), keep_last_messages=6)
    steps = [r for r in store.records(spec.run_id) if r.get("compaction") == "summary"]
    assert steps and all(r["compaction_error"].startswith("invalid summary") for r in steps)
    assert all(r["llm_call"] and r["cost_usd"] > 0 for r in steps)  # the failed call still cost tokens
    notes = [e["note"]["content"] for _, e in store.events(spec.run_id) if e["kind"] == "trim"]
    assert notes and all("Older messages were removed" in n for n in notes)  # the window's note
    assert all(r.ok for r in rebuild(store.events(spec.run_id)))


class CrashOnFirstSummary:
    def __init__(self) -> None:
        self.server, self.crashed = FakeServer(operator), False

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if not self.crashed and is_summary(json.loads(request.content)):
            self.crashed = True
            raise SimulatedCrash("killed while the summary call was in flight")
        return self.server(request)


def test_a_run_killed_inside_a_summary_compaction_redoes_it_on_resume() -> None:
    spec = make_spec("llm", horizon=40, session_len=100,
                     llm=LLMConfig(model="fake", compaction="summary", context_budget_tokens=2600,
                                   keep_last_messages=6).to_dict())

    def agent(transport: Any) -> LLMAgent:
        return LLMAgent(spec, get_family("reactor"), transport=httpx.MockTransport(transport))

    whole = Store(":memory:")
    Runner(whole, runs_dir=None).start(spec, agent(FakeServer(operator)))
    crashed = Store(":memory:")
    with pytest.raises(SimulatedCrash):
        Runner(crashed, runs_dir=None).start(spec, agent(CrashOnFirstSummary()))
    first = next(r["step"] for r in whole.records(spec.run_id) if r.get("compaction") == "summary")
    assert len(crashed.records(spec.run_id)) == first  # nothing of the killed step was committed
    Runner(crashed, runs_dir=None).resume(spec.run_id, agent(FakeServer(operator)))
    assert crashed.events(spec.run_id) == whole.events(spec.run_id)
    strip = ("llm_latency_ms",)
    assert ([{k: v for k, v in r.items() if k not in strip} for r in crashed.records(spec.run_id)]
            == [{k: v for k, v in r.items() if k not in strip} for r in whole.records(spec.run_id)])


def test_the_default_mode_is_not_stored() -> None:
    stored = LLMConfig().to_dict()
    assert "compaction" not in stored and "micro_keep_tool_results" not in stored
