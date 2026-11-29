"""Backend A for the fault suite: our own runtime on Postgres (worker.py, sender.py, store.py)."""

from __future__ import annotations

import subprocess
import sys
from typing import Any

import psycopg
from psycopg.types.json import Jsonb

from horizon_bench.runtime import db
from horizon_bench.runtime.suite import TENANTS, FakeServices, env_with, reactor_spec, rental_spec, task_id

HARNESS_VERSION = "t14-v1"


class PgBackend:
    name = "own runtime (Postgres)"

    def __init__(self, dsn: str, svc: FakeServices, lease_s: float = 3.0) -> None:
        self.dsn, self.svc, self.lease = dsn, svc, lease_s

    def _admin(self) -> psycopg.Connection[Any]:
        return psycopg.connect(self.dsn, autocommit=True)

    def setup(self) -> None:
        db.migrate(self.dsn)
        self.svc.reset()

    def create_tasks(self, n: int, scenario: str, seed0: int) -> list[str]:
        ids = []
        with self._admin() as conn:
            for i in range(n):
                seed = seed0 + i
                tid = task_id(scenario, seed)
                spec = rental_spec(tid, seed) if scenario == "rental" else reactor_spec(tid, seed)
                conn.execute("INSERT INTO tasks (task_id, tenant_id, scenario, spec, harness_version, "
                             "idempotency_key) VALUES (%s, %s, %s, %s, %s, %s)",
                             (tid, TENANTS[i % len(TENANTS)], scenario, Jsonb(spec.model_dump()), HARNESS_VERSION,
                              f"create-{tid}"))
                ids.append(tid)
        return ids

    def start_worker(self, name: str, env: dict[str, str] | None = None) -> subprocess.Popen[bytes]:
        e = env_with(env)
        mode = e.get("HB_RT_SIDE_EFFECTS", "outbox")
        return subprocess.Popen([sys.executable, "-m", "horizon_bench.runtime.worker", "--dsn", self.dsn, "--name",
                                 name, "--model-url", self.svc.url, "--sink-url", self.svc.url, "--lease",
                                 str(self.lease), "--side-effects", mode], env=e)

    def start_sender(self, name: str, env: dict[str, str] | None = None) -> subprocess.Popen[bytes] | None:
        return subprocess.Popen([sys.executable, "-m", "horizon_bench.runtime.sender", "--dsn", self.dsn,
                                 "--sink-url", self.svc.url], env=env_with(env))

    def states(self) -> dict[str, str]:
        with self._admin() as conn:
            return {r[0]: r[1] for r in conn.execute("SELECT task_id, status FROM tasks").fetchall()}

    def held_by(self, worker: str) -> list[str]:
        with self._admin() as conn:
            return [r[0] for r in conn.execute("SELECT task_id FROM tasks WHERE status = 'running' AND "
                                               "lease_owner = %s", (worker,)).fetchall()]

    def step_saves(self) -> list[tuple[str, int, str, float]]:
        with self._admin() as conn:
            rows = conn.execute("SELECT task_id, step, worker || ':' || fencing_token, "
                                "extract(epoch FROM saved_at) FROM task_steps").fetchall()
        # a worker name is reused by its replacement, so the identity of a writer is name + fencing token
        return [(r[0], r[1], r[2], float(r[3])) for r in rows]

    def stale_writes(self) -> int:
        with self._admin() as conn:
            row = conn.execute("SELECT count(*) FROM stale_writes").fetchone()
            return int(row[0]) if row else 0

    def task_latencies(self) -> list[float]:
        with self._admin() as conn:
            rows = conn.execute("SELECT extract(epoch FROM finished_at - created_at) FROM tasks "
                                "WHERE status = 'done'").fetchall()
        return [float(r[0]) for r in rows]

    def approve_pending(self) -> int:
        with self._admin() as conn:
            cur = conn.execute("UPDATE approvals SET status = 'approved', version = version + 1, decided_by = "
                               "'suite', decided_at = clock_timestamp() WHERE status = 'pending' RETURNING task_id")
            tasks = [r[0] for r in cur.fetchall()]
            if tasks:
                conn.execute("UPDATE tasks SET status = 'queued', next_run_at = clock_timestamp() "
                             "WHERE task_id = ANY(%s) AND status = 'waiting_approval'", (tasks,))
        return len(tasks)

    def drop_connections(self) -> None:
        with self._admin() as conn:
            conn.execute("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE usename = %s",
                         (db.APP_ROLE,))

    def rls_check(self, per_tenant: int = 10) -> dict[str, Any]:
        """F7: seed rooms and bills for three tenants, then run the query a careless handler would write, with no
        tenant filter, as the app role. Postgres adds the tenant condition itself (row-level security)."""
        with self._admin() as conn:
            for t in TENANTS:
                for i in range(per_tenant):
                    conn.execute("INSERT INTO rooms VALUES (%s, %s, %s)", (t, f"r{i}", Jsonb({"rent": 3000 + i})))
                    conn.execute("INSERT INTO bills VALUES (%s, %s, %s)", (t, f"b{i}", Jsonb({"due": 100 + i})))
        total = per_tenant * len(TENANTS)
        seen: dict[str, Any] = {}
        checks: dict[str, bool] = {}
        with db.connect(self.dsn) as app:  # hb_app: NOSUPERUSER NOBYPASSRLS
            for t in TENANTS:
                with app.transaction():
                    app.execute("SELECT set_config('app.tenant', %s, true)", (t,))  # local to this transaction
                    rows = app.execute("SELECT tenant_id FROM rooms").fetchall()        # the forgotten filter
                    bills = app.execute("SELECT tenant_id FROM bills").fetchall()
                seen[t] = {"rooms": len(rows), "bills": len(bills)}
                checks[f"{t} sees only its own rows"] = (
                    len(rows) == per_tenant and len(bills) == per_tenant and {r[0] for r in rows} == {t})
            n = app.execute("SELECT count(*) FROM rooms").fetchone()
            seen["after the transaction (tenant cleared)"] = int(n[0]) if n else -1
            checks["no tenant set: no rows"] = seen["after the transaction (tenant cleared)"] == 0
            app.commit()
            with app.transaction():
                app.execute("SELECT set_config('app.tenant', 'org_a', true)")
                cur = app.execute("UPDATE bills SET data = '{}'::jsonb WHERE tenant_id = 'org_b'")
                seen["org_a updates org_b bills"] = cur.rowcount
            checks["cross-tenant update touches nothing"] = seen["org_a updates org_b bills"] == 0
            refused = False
            try:
                with app.transaction():
                    app.execute("SELECT set_config('app.tenant', 'org_a', true)")
                    app.execute("INSERT INTO bills VALUES ('org_b', 'planted', '{}')")
            except psycopg.errors.InsufficientPrivilege:  # new row violates row-level security policy
                refused = True
            checks["cross-tenant insert refused"] = refused
        with self._admin() as conn:
            n = conn.execute("SELECT count(*) FROM rooms").fetchone()
            seen["superuser (bypasses RLS)"] = int(n[0]) if n else -1
        checks["the superuser still sees all, so the app must never connect as one"] = (
            seen["superuser (bypasses RLS)"] == total)
        note = (f"{per_tenant} rooms and {per_tenant} bills per tenant, {len(TENANTS)} tenants; "
                f"SELECT * FROM rooms as hb_app returns {seen['org_a']['rooms']} for org_a, "
                f"{seen['after the transaction (tenant cleared)']} with no tenant set, "
                f"{seen['superuser (bypasses RLS)']} as the superuser")
        return {"checks": checks, "detail": seen, "note": note}

    def reactor_report(self, deadline_s: float = 1.0) -> dict[str, Any]:
        """R1: degraded steps, retries, the longest gap between two saved steps of one task, and per verdict check
        the number of tasks that passed it."""
        with self._admin() as conn:
            steps, degraded = conn.execute("SELECT count(*), count(*) FILTER (WHERE record->>'note' LIKE "
                                           "'degraded%') FROM task_steps").fetchone() or (0, 0)
            retries = conn.execute("SELECT coalesce(sum(retries), 0) FROM tasks").fetchone()
            gap = conn.execute("SELECT max(g) FROM (SELECT extract(epoch FROM saved_at - lag(saved_at) OVER "
                               "(PARTITION BY task_id ORDER BY step)) AS g FROM task_steps) x").fetchone()
            verdicts = [r[0] for r in conn.execute("SELECT verdict FROM tasks WHERE status = 'done'").fetchall()]
        checks: dict[str, int] = {}
        for v in verdicts:
            for k, ok in (v or {}).get("checks", {}).items():
                checks[k] = checks.get(k, 0) + int(bool(ok))
        return {"steps": int(steps), "degraded_steps": int(degraded), "retries": int(retries[0]) if retries else 0,
                "max_step_gap_s": round(float(gap[0] or 0.0), 2) if gap else 0.0, "deadline_s": deadline_s,
                "checks": checks, "tasks_done": len(verdicts)}

    def teardown(self) -> None:
        pass
