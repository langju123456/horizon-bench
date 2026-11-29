"""T14 runtime. Unit tests run anywhere; the Postgres tests need HB_PG_DSN (an admin DSN to a scratch database:
they drop and recreate its public schema) and are skipped without it."""

from __future__ import annotations

import os
import threading
from http.server import ThreadingHTTPServer
from typing import Any

import httpx
import pytest

pytest.importorskip("psycopg")  # the runtime's optional dependency (pip install -e ".[runtime]")

from horizon_bench.runtime import db
from horizon_bench.runtime.fakesvc import State, make_handler
from horizon_bench.runtime.store import _clean, side_effect

DSN = os.environ.get("HB_PG_DSN")
needs_pg = pytest.mark.skipif(not DSN, reason="HB_PG_DSN not set")


def test_app_dsn_swaps_the_user_for_the_unprivileged_role() -> None:
    assert db.app_dsn("host=h port=1 user=postgres dbname=hb") == "host=h port=1 user=hb_app dbname=hb"
    assert db.app_dsn("host=h dbname=hb").endswith("user=hb_app")


def test_only_successful_outside_actions_are_side_effects_and_nan_becomes_null() -> None:
    assert side_effect({"tool": "reply", "args": {}, "result": {"ok": True}})
    assert not side_effect({"tool": "reply", "args": {}, "result": {"ok": False, "error": "DENIED"}})
    assert not side_effect({"tool": "get_room", "args": {}, "result": {"ok": True}})
    assert _clean({"a": [float("nan"), 1.0]}) == {"a": [None, 1.0]}


def test_the_sink_tells_a_resent_key_from_a_second_effect() -> None:
    state = State(scale=1000)
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(state))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"
    one = {"task_id": "t", "step": 3, "tool": "reply", "args": {"text": "hi"}}
    for key in ("k1", "k1", "k2"):  # k1 resent (harmless), k2 = the same action under a new key (a duplicate)
        httpx.post(url + "/sink", json={"key": key, **one})
    httpx.post(url + "/control", json={"mode": "rate_limit", "seconds": 5})
    assert httpx.post(url + "/model", json={}).status_code == 429
    s = httpx.get(url + "/stats").json()
    assert (s["effects"], s["duplicate_deliveries"], s["logical_duplicates"], s["rate_limited"]) == (2, 1, 1, 1)
    server.shutdown()


@pytest.fixture
def pg() -> Any:
    assert DSN is not None
    db.migrate(DSN)
    return DSN


@needs_pg
def test_a_stale_token_is_refused_and_logged(pg: str) -> None:
    from psycopg.types.json import Jsonb

    from horizon_bench.runtime.store import PgTaskStore, StaleWriter
    from horizon_bench.runtime.suite import rental_spec

    spec = rental_spec("t-1", 1)
    with db.connect(pg, app=False, autocommit=True) as admin:
        admin.execute("INSERT INTO tasks (task_id, tenant_id, scenario, spec, harness_version, status, "
                      "fencing_token) VALUES ('t-1', 'org_a', 'rental', %s, 'v', 'running', 7)",
                      (Jsonb(spec.model_dump()),))
    conn = db.connect(pg)
    rec = {"step": 0, "tool": "reply", "args": {"text": "x"}, "result": {"ok": True}}
    old = PgTaskStore(conn, "t-1", "w-old", 6, 3.0, "org_a")
    with pytest.raises(StaleWriter):
        old.save_step("t-1", rec, {"x": 1})
    PgTaskStore(conn, "t-1", "w-new", 7, 3.0, "org_a").save_step("t-1", rec, {"x": 1})
    with db.connect(pg, app=False) as admin:
        assert admin.execute("SELECT count(*) FROM stale_writes").fetchone()[0] == 1  # type: ignore[index]
        assert admin.execute("SELECT idempotency_key FROM outbox").fetchall() == [("t-1:0:reply",)]
    conn.close()


@needs_pg
def test_tasks_run_end_to_end_with_their_side_effects_once() -> None:
    from horizon_bench.runtime.pgbackend import PgBackend
    from horizon_bench.runtime.suite import FakeServices, Suite

    assert DSN is not None
    svc = FakeServices(18799, scale=50)
    try:
        suite = Suite(PgBackend(DSN, svc), svc, workers=2, timeout_s=90)
        res = suite.baseline(6)
        assert res.done == 6 and res.lost == 0 and res.logical_duplicates == 0 and res.effects > 0
    finally:
        svc.stop()


@needs_pg
def test_rls_hides_other_tenants_rows_from_a_query_without_a_filter(pg: str) -> None:
    from horizon_bench.runtime.pgbackend import PgBackend
    from horizon_bench.runtime.suite import FakeServices

    out = PgBackend(pg, FakeServices.__new__(FakeServices)).rls_check(per_tenant=3)
    assert all(out["checks"].values()), out
    assert out["detail"]["org_a"] == {"rooms": 3, "bills": 3} and out["detail"]["superuser (bypasses RLS)"] == 9


@needs_pg
def test_a_decided_approval_makes_a_parked_task_claimable_even_if_nobody_requeues_it(pg: str) -> None:
    from psycopg.types.json import Jsonb

    from horizon_bench.runtime.suite import rental_spec
    from horizon_bench.runtime.worker import Worker

    with db.connect(pg, app=False, autocommit=True) as admin:
        admin.execute("INSERT INTO tasks (task_id, tenant_id, scenario, spec, harness_version, status) VALUES "
                      "('t-2', 'org_a', 'rental', %s, 'v', 'waiting_approval')",
                      (Jsonb(rental_spec("t-2", 2).model_dump()),))
        admin.execute("INSERT INTO approvals (task_id, step, action) VALUES ('t-2', 4, '{}')")
    w = Worker(pg, "w-test", "http://127.0.0.1:9")
    with db.connect(pg) as conn:
        assert w.claim(conn) is None  # still pending: no worker takes it
        with db.connect(pg, app=False, autocommit=True) as admin:
            admin.execute("UPDATE approvals SET status = 'approved' WHERE task_id = 't-2'")  # status stays parked
        task = w.claim(conn)
        assert task is not None and task["task_id"] == "t-2" and task["was"] == "waiting_approval"


@needs_pg
def test_api_create_is_idempotent_and_an_approval_needs_the_current_version(pg: str) -> None:
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from horizon_bench.runtime.api import create_app

    c = TestClient(create_app(pg))
    h = {"X-Tenant": "org_a", "Idempotency-Key": "create-0001"}
    first = c.post("/v1/tasks", json={"scenario": "rental", "seed": 5}, headers=h)
    again = c.post("/v1/tasks", json={"scenario": "rental", "seed": 5}, headers=h)
    assert (first.status_code, again.status_code) == (201, 200)
    tid = first.json()["task_id"]
    assert again.json()["task_id"] == tid
    assert c.post("/v1/tasks", json={"scenario": "rental", "seed": 6}, headers=h).status_code == 409
    assert c.get(f"/v1/tasks/{tid}", headers={"X-Tenant": "org_b"}).status_code == 404  # another tenant's task

    with db.connect(pg, app=False, autocommit=True) as admin:  # a worker parked it at step 3
        admin.execute("UPDATE tasks SET status = 'waiting_approval' WHERE task_id = %s", (tid,))
        admin.execute("INSERT INTO approvals (task_id, step, action) VALUES (%s, 3, '{}')", (tid,))
    url = f"/v1/tasks/{tid}/approvals/3"
    ok = c.post(url, json={"decision": "approved", "by": "ann"}, headers={"X-Tenant": "org_a", "If-Match": '"1"'})
    late = c.post(url, json={"decision": "rejected", "by": "bob"}, headers={"X-Tenant": "org_a", "If-Match": '"1"'})
    assert ok.status_code == 200 and ok.headers["ETag"] == '"2"'
    assert late.status_code == 412 and late.json()["detail"]["version"] == 2  # bob saw an old version: refused
    assert ok.json()["approvals"][0]["status"] == "approved"

    gone = c.post(f"/v1/tasks/{tid}/cancel", headers={"X-Tenant": "org_a"})
    assert gone.status_code == 202 and gone.json()["status"] == "cancelled"
