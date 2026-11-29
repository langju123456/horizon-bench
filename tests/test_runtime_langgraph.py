"""T14 backend C (LangGraph). The workload test runs anywhere; the rest need langgraph and a Postgres in HB_PG_DSN
and skip otherwise. They run in their own schema (lgtest), so they do not touch a fault run's tables."""

from __future__ import annotations

import os
from typing import Any

import pytest

from horizon_bench.runtime_langgraph.workload import HORIZON, SIDE_EFFECT_TOOLS, decide, execute, initial_state


def test_shift_runs_to_a_report_without_any_runtime() -> None:
    state = initial_state("t0", 3)
    keys = []
    while not state["done"]:
        state.update(decide(state))
        update, out = execute(state, "approve")
        if out["tool"] in SIDE_EFFECT_TOOLS and out["ok"]:
            keys.append(f"t0:{out['step']}:{out['tool']}")
        state.update(update)
    assert state["report"] is not None and state["step"] <= HORIZON
    assert keys and len(keys) == len(set(keys))  # one key per side effect, so the sink can count repeats


def _dsn() -> str:
    pytest.importorskip("langgraph.checkpoint.postgres")
    psycopg = pytest.importorskip("psycopg")
    dsn = os.environ.get("HB_PG_DSN")
    if not dsn:
        pytest.skip("HB_PG_DSN not set")
    try:
        with psycopg.connect(dsn, autocommit=True, connect_timeout=2) as c:
            c.execute("create schema if not exists lgtest")
    except psycopg.Error as e:
        pytest.skip(f"no Postgres at HB_PG_DSN: {e}")
    sep = "&" if "?" in dsn else "?"
    return f"{dsn}{sep}options=-csearch_path%3Dlgtest"


@pytest.fixture()
def dsn(monkeypatch: pytest.MonkeyPatch) -> str:
    d = _dsn()
    from horizon_bench.runtime_langgraph import graph, worker

    monkeypatch.setattr(graph, "latency", lambda *_: 0.0)
    worker.setup(d, reset=True)
    return d


def _app(dsn: str) -> Any:
    from langgraph.checkpoint.postgres import PostgresSaver

    from horizon_bench.runtime_langgraph import graph, worker

    return graph.build().compile(checkpointer=PostgresSaver(worker.saver_conn(dsn)))


def test_claim_is_fenced(dsn: str) -> None:
    from horizon_bench.runtime_langgraph import queue

    conn = queue.connect(dsn)
    queue.enqueue(conn, [("t1", "tenant0", 1)])
    a = queue.claim(conn, "A", 30.0)
    assert a is not None and queue.claim(conn, "B", 30.0) is None  # held: nobody else gets it
    conn.execute("update lg_tasks set lease_expires_at = now() - interval '1 second'")
    b = queue.claim(conn, "B", 30.0)
    assert b is not None and b.token == a.token + 1
    assert not queue.heartbeat(conn, a, 30.0) and not queue.finish(conn, a, True)  # the zombie is rejected
    assert queue.finish(conn, b, True)


def test_shift_with_approval_parks_and_finishes(dsn: str) -> None:
    from horizon_bench.runtime_langgraph import queue, worker
    from horizon_bench.runtime_langgraph.graph import Runtime

    conn = queue.connect(dsn)
    queue.enqueue(conn, [("t2", "tenant0", 2)])  # seed 2 asks for an approval at step 5
    app, rt, outcomes = _app(dsn), Runtime(dsn, "w"), []
    while (c := queue.claim(conn, "w", 30.0)) is not None:
        outcomes.append(worker.run_one(app, rt, c, approval_wait_s=0.0, durability="sync"))
    assert outcomes == ["parked", "done"]
    status, owner, ok = conn.execute("select status, lease_owner, report_ok from lg_tasks").fetchone()
    assert (status, owner, ok) == ("done", None, True)
    n, distinct = conn.execute("select count(*), count(distinct key) from lg_sink").fetchone()
    assert n == distinct > 0
    assert conn.execute("select count(*) from checkpoints where thread_id = 't2'").fetchone()[0] > 20


class _Crash(Exception):
    pass


def test_crash_after_side_effect_resends_once_and_dedupes(dsn: str, monkeypatch: pytest.MonkeyPatch) -> None:
    from horizon_bench.runtime_langgraph import graph, queue, worker

    def die(code: int) -> None:
        raise _Crash(code)

    monkeypatch.setattr(graph.os, "_exit", die)
    monkeypatch.setattr(graph, "_draw", lambda key: 0.0)  # crash on the first side effect, once per key
    conn = queue.connect(dsn)
    queue.enqueue(conn, [("t3", "tenant0", 3)])
    app, rt = _app(dsn), graph.Runtime(dsn, "w", crash_prob=1.0)
    crashes = 0
    while (c := queue.claim(conn, "w", 30.0)) is not None:
        try:
            worker.run_one(app, rt, c, approval_wait_s=0.0, durability="sync")
        except _Crash:
            crashes += 1
            conn.execute("update lg_tasks set lease_expires_at = now() - interval '1 second'")
    deliveries, keys = conn.execute("select count(*), count(distinct key) from lg_sink").fetchone()
    effects = conn.execute("select count(*) from lg_effects").fetchone()[0]
    assert crashes == keys  # every side effect crashed once, after leaving and before its checkpoint
    assert deliveries == 2 * keys  # LangGraph re-ran the tool node on resume: each sent twice
    assert effects == keys  # the receiver's key check applies each once
    assert conn.execute("select status from lg_tasks").fetchone()[0] == "done"


def test_without_a_stable_key_a_resend_becomes_a_second_effect(dsn: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """The F3 control: the same crashes, but each delivery carries a fresh key, so the receiver applies resends."""
    from horizon_bench.runtime_langgraph import graph, queue, worker

    def die(code: int) -> None:
        raise _Crash(code)

    monkeypatch.setattr(graph.os, "_exit", die)
    monkeypatch.setattr(graph, "_draw", lambda key: 0.0)
    conn = queue.connect(dsn)
    queue.enqueue(conn, [("t4", "tenant0", 3)])
    app, rt = _app(dsn), graph.Runtime(dsn, "w", crash_prob=1.0, idem_key=False)
    while (c := queue.claim(conn, "w", 30.0)) is not None:
        try:
            worker.run_one(app, rt, c, approval_wait_s=0.0, durability="sync")
        except _Crash:
            conn.execute("update lg_tasks set lease_expires_at = now() - interval '1 second'")
    deliveries, logical = conn.execute("select count(*), count(distinct logical) from lg_sink").fetchone()
    effects = conn.execute("select count(*) from lg_effects").fetchone()[0]
    assert deliveries == 2 * logical and effects == deliveries  # every resend applied as a new effect
