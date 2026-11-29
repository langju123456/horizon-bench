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

    def teardown(self) -> None:
        pass
