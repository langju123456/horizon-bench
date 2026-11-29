"""T1 cache probes: each changes exactly one part of the request, nothing else, and still rebuilds from the log."""

from __future__ import annotations

import itertools
from typing import Any

import httpx
import pytest

from conftest import make_spec, run
from horizon_bench.agents.llm import LLMAgent, LLMConfig
from horizon_bench.events import rebuild
from horizon_bench.family import get_family
from test_events import reply
from test_llm_agent import FakeServer


def go(probe: str, run_batch: str = "probe") -> tuple[list[dict[str, Any]], Any, Any]:
    spec = make_spec("llm", horizon=24, session_len=100, batch=run_batch,
                     llm=LLMConfig(model="fake", cache_probe=probe, context_budget_tokens=10**6).to_dict())
    server = FakeServer(reply)
    _, store = run(spec, LLMAgent(spec, get_family("reactor"), transport=httpx.MockTransport(server)))
    return server.requests, store, spec


def actions(store: Any, spec: Any) -> list[Any]:
    return [(r["tool"], r["args"], r["result"]) for r in store.records(spec.run_id)]


def test_base_requests_only_grow_at_the_end() -> None:
    reqs, _, _ = go("none")
    for prev, nxt in itertools.pairwise(reqs):
        assert nxt["tools"] == prev["tools"]
        assert nxt["messages"][:len(prev["messages"])] == prev["messages"]  # append-only: the cached prefix holds


def test_ts_prefix_changes_only_the_start_of_the_system_prompt() -> None:
    base, b_store, b_spec = go("none")
    reqs, store, spec = go("ts-prefix")
    for a, b in zip(base, reqs, strict=True):
        assert b["tools"] == a["tools"] and b["messages"][1:] == a["messages"][1:]
        head, _, rest = b["messages"][0]["content"].partition("\n\n")
        assert head.startswith("Current time: ") and rest == a["messages"][0]["content"]
    assert actions(store, spec) == actions(b_store, b_spec)  # tool results and the trace are untouched
    assert all(r.ok for r in rebuild(store.events(spec.run_id)))


def test_ts_suffix_changes_only_the_end_of_the_last_message() -> None:
    base, _, _ = go("none")
    reqs, store, spec = go("ts-suffix")
    for a, b in zip(base, reqs, strict=True):
        assert b["tools"] == a["tools"] and b["messages"][:-1] == a["messages"][:-1]
        body, _, tail = b["messages"][-1]["content"].rpartition("\n\n")
        assert body == a["messages"][-1]["content"] and tail.startswith("Current time: ")
    assert all(r.ok for r in rebuild(store.events(spec.run_id)))


def test_tool_shuffle_changes_only_the_order_and_replays_the_same_orders() -> None:
    base, _, _ = go("none")
    reqs, store, spec = go("tool-shuffle")
    again, _, _ = go("tool-shuffle")
    orders = [[t["function"]["name"] for t in r["tools"]] for r in reqs]
    assert len({tuple(o) for o in orders}) > 1  # it really moves
    for a, b in zip(base, reqs, strict=True):
        assert b["messages"] == a["messages"]
        assert sorted(b["tools"], key=lambda t: t["function"]["name"]) == sorted(
            a["tools"], key=lambda t: t["function"]["name"])
    assert orders == [[t["function"]["name"] for t in r["tools"]] for r in again]
    assert all(r.ok for r in rebuild(store.events(spec.run_id)))


@pytest.mark.parametrize("probe", ["ts-prefix", "ts-suffix", "tool-shuffle"])
def test_the_kept_conversation_never_contains_the_probe(probe: str) -> None:
    _, store, spec = go(probe)
    kept = store.checkpoint(spec.run_id)["policy"]["messages"]
    assert not any("Current time:" in str(m.get("content")) for m in kept)
