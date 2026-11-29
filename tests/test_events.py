"""The session event log: every model request can be rebuilt exactly, also across trims, resets and a crash."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

import httpx
import pytest

from conftest import make_spec
from horizon_bench.agents.llm import LLMAgent, LLMConfig
from horizon_bench.cli import main
from horizon_bench.events import rebuild
from horizon_bench.family import get_family
from horizon_bench.runner import Runner, SimulatedCrash
from horizon_bench.store import Store
from test_llm_agent import FakeServer, call, completion


def reply(body: dict[str, Any], n: int) -> dict[str, Any]:  # depends only on the conversation
    k = sum(1 for m in body["messages"] if m["role"] == "tool")
    if k % 5 == 4:  # sometimes two calls in one reply: the second runs at the next step with no new request
        return completion(call("read_sensor", {"name": "temp"}, cid=f"a{k}"), call("get_alarms", {}, cid=f"b{k}"))
    name, args = [("read_sensor", {"name": "temp"}), ("set_coolant", {"pct": 50 + k % 3}), ("get_alarms", {}),
                  ("read_sensor", {"name": "pressure"})][k % 4]
    return completion(call(name, args, cid=f"k{k}"))


def spec_with_trims_and_resets() -> Any:
    # a small context budget forces rolling-window trims; session_len 20 forces two context resets in 50 steps
    return make_spec("llm", horizon=50, session_len=20,
                     llm=LLMConfig(model="fake", context_budget_tokens=2500, keep_last_messages=8).to_dict())


def agent(spec: Any) -> LLMAgent:
    return LLMAgent(spec, get_family("reactor"), transport=httpx.MockTransport(FakeServer(reply)))


def test_every_request_is_rebuilt_exactly_across_trims_and_resets() -> None:
    spec = spec_with_trims_and_resets()
    store = Store(":memory:")
    Runner(store, runs_dir=None).start(spec, agent(spec))
    events = store.events(spec.run_id)
    kinds = [e["kind"] for _, e in events]
    assert kinds.count("tools") == 1 and kinds.count("reset") == 3 and kinds.count("trim") >= 1
    requests = rebuild(events)
    calls = [r for r in store.records(spec.run_id) if r["llm_call"]]
    assert len(requests) == len(calls) > 0
    assert all(r.ok for r in requests)
    assert [r.recorded_sha256 for r in requests] == [r["request_sha256"] for r in calls]


def test_a_crash_and_resume_logs_the_same_events_as_an_uninterrupted_run() -> None:
    spec = spec_with_trims_and_resets()
    whole = Store(":memory:")
    Runner(whole, runs_dir=None).start(spec, agent(spec))
    crashed = Store(":memory:")
    with pytest.raises(SimulatedCrash):
        Runner(crashed, runs_dir=None).start(spec, agent(spec), crash_after=27)
    Runner(crashed, runs_dir=None).resume(spec.run_id, agent(spec))
    assert crashed.events(spec.run_id) == whole.events(spec.run_id)
    assert all(r.ok for r in rebuild(crashed.events(spec.run_id)))


def test_events_are_append_only() -> None:
    spec = make_spec("llm", horizon=6, llm=LLMConfig(model="fake").to_dict())
    store = Store(":memory:")
    Runner(store, runs_dir=None).start(spec, agent(spec))
    with pytest.raises(sqlite3.DatabaseError, match="append-only"), store.db:
        store.db.execute("UPDATE session_events SET event = '{}'")


def test_a_tampered_event_is_caught_by_the_hash(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    spec = make_spec("llm", horizon=12, llm=LLMConfig(model="fake").to_dict())
    store = Store(tmp_path / "hb.sqlite")
    Runner(store, runs_dir=None).start(spec, agent(spec))
    assert main(["--runs-dir", str(tmp_path), "request", spec.run_id]) == 0
    assert "model requests rebuilt exactly" in capsys.readouterr().out
    step = next(s for s, e in store.events(spec.run_id) if e["kind"] == "request")
    assert main(["--runs-dir", str(tmp_path), "request", spec.run_id, "--step", str(step)]) == 0
    # rewrite one appended tool result (bypassing the trigger the way a corrupted copy would look)
    with store.db:
        store.db.execute("DROP TRIGGER session_events_append_only")
        row = store.db.execute("SELECT step, idx, event FROM session_events WHERE event LIKE '%\"role\": \"tool\"%' "
                               "LIMIT 1").fetchone()
        store.db.execute("DELETE FROM session_events WHERE run_id = ? AND step = ? AND idx = ?",
                         (spec.run_id, row[0], row[1]))
        store.db.execute("INSERT INTO session_events VALUES (?, ?, ?, ?)",
                         (spec.run_id, row[0], row[1], row[2].replace('"content": "', '"content": "X', 1)))
    store.db.close()
    assert main(["--runs-dir", str(tmp_path), "request", spec.run_id]) == 1
    assert "mismatch at steps" in capsys.readouterr().out


def test_scripted_runs_log_no_events() -> None:
    spec = make_spec("pid", horizon=10)
    store = Store(":memory:")
    Runner(store, runs_dir=None).start(spec)
    assert store.events(spec.run_id) == []
