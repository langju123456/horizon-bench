"""A worker process: claim a task, run it step by step through the kernel's Runner, repeat.

Claim: ``SELECT ... FOR UPDATE SKIP LOCKED`` over tasks that are queued, due for a retry, running with an expired
lease (their holder died), or waiting for an approval that has been decided (so a decision that lands while the
worker is still parking the task is not lost). Order: abandoned tasks first, then tasks already started (back from an
approval or a retry) in the order they started, then new ones: work in progress finishes before new work begins.

The claim raises the fencing token. A heartbeat thread renews the lease every third of it on its own connection; if
the renewal finds a newer token, this worker has lost the task and its next write will be refused by the store
anyway. Outcomes of a claim:

* the run ends -> ``done`` (written by the fenced ``finish_run``);
* ``ParkForApproval`` -> ``waiting_approval`` with an approvals row; no worker is held while a human decides;
* ``ModelUnavailable`` -> ``waiting_retry`` with exponential backoff and full jitter (AWS architecture blog's
  recommendation), ``retries`` counts them;
* ``StaleWriter`` -> nothing: the task belongs to someone else now;
* a lost connection (``OperationalError``, ``InterfaceError``) -> reconnect; the task is picked up again when its
  lease expires;
* anything else -> ``failures`` + 1; past ``MAX_FAILURES`` the task is ``failed`` (dead letter, for a human).
"""

from __future__ import annotations

import argparse
import contextlib
import os
import random
import signal
import threading
import time
import traceback
from typing import Any

import psycopg

from horizon_bench.agents.base import Action
from horizon_bench.runner import Runner, make_policy
from horizon_bench.runtime.db import connect
from horizon_bench.runtime.policies import FakeModelPolicy, ModelUnavailable, ParkForApproval
from horizon_bench.runtime.store import J, PgTaskStore, StaleWriter, TaskCancelled
from horizon_bench.spec import RunSpec

MAX_FAILURES = 5
LOST_CONNECTION = (psycopg.OperationalError, psycopg.InterfaceError)
CLAIM = """
WITH c AS (
    SELECT task_id, status AS was, lease_expires_at FROM tasks
    WHERE (status IN ('queued', 'waiting_retry') AND next_run_at <= clock_timestamp())
       OR (status = 'running' AND lease_expires_at < clock_timestamp())
       OR (status = 'waiting_approval' AND NOT EXISTS (
               SELECT 1 FROM approvals a WHERE a.task_id = tasks.task_id AND a.status = 'pending'))
    ORDER BY (status = 'running') DESC, priority DESC, started_at NULLS LAST, next_run_at
    LIMIT 1
    FOR UPDATE SKIP LOCKED
)
UPDATE tasks t SET status = 'running', lease_owner = %(w)s,
       lease_expires_at = clock_timestamp() + %(lease)s * interval '1 second',
       fencing_token = nextval('fencing_seq'), claims = t.claims + 1,
       takeovers = t.takeovers + (c.was = 'running')::int, started_at = coalesce(t.started_at, clock_timestamp())
FROM c WHERE t.task_id = c.task_id
RETURNING t.task_id, t.fencing_token, t.spec, t.tenant_id, t.scenario, t.retries, c.was
"""


class Heartbeat(threading.Thread):
    def __init__(self, dsn: str, task_id: str, token: int, lease_s: float) -> None:
        super().__init__(daemon=True)
        self.dsn, self.task_id, self.token, self.lease = dsn, task_id, token, lease_s
        self.stop_event, self.lost = threading.Event(), threading.Event()

    def run(self) -> None:
        try:
            with connect(self.dsn, autocommit=True) as conn:
                while not self.stop_event.wait(self.lease / 3):
                    cur = conn.execute("UPDATE tasks SET lease_expires_at = clock_timestamp() + %s * interval "
                                       "'1 second' WHERE task_id = %s AND fencing_token = %s AND status = 'running'",
                                       (self.lease, self.task_id, self.token))
                    if cur.rowcount == 0:
                        self.lost.set()
                        return
        except psycopg.Error:
            self.lost.set()

    def stop(self) -> None:
        self.stop_event.set()


class Worker:
    def __init__(self, dsn: str, name: str, model_url: str, lease_s: float = 3.0, poll_s: float = 0.05,
                 side_effects: str = "outbox", sink_url: str | None = None, deadline_s: float = 1.0) -> None:
        self.dsn, self.name, self.model_url, self.lease, self.poll = dsn, name, model_url, lease_s, poll_s
        self.side_effects, self.sink, self.deadline = side_effects, sink_url, deadline_s
        self.stopping = False

    # ---- one claim ---------------------------------------------------------------------------
    def claim(self, conn: psycopg.Connection[Any]) -> dict[str, Any] | None:
        with conn.cursor() as cur:
            row = cur.execute(CLAIM, {"w": self.name, "lease": self.lease}).fetchone()
        conn.commit()
        if row is None:
            return None
        return {"task_id": row[0], "token": row[1], "spec": row[2], "tenant": row[3], "scenario": row[4],
                "retries": row[5], "was": row[6]}

    def _guarded(self, conn: psycopg.Connection[Any], task: dict[str, Any], sql: str, params: tuple[Any, ...]) -> bool:
        """An update that applies only while this worker still holds the task."""
        with conn.cursor() as cur:
            cur.execute(sql + " AND fencing_token = %s", (*params, task["token"]))
            n = cur.rowcount
        conn.commit()
        return n == 1

    def approval(self, conn: psycopg.Connection[Any], task: dict[str, Any]) -> Any:
        def decide(step: int, action: Action) -> str | None:
            with conn.cursor() as cur:
                row = cur.execute("SELECT status FROM approvals WHERE task_id = %s AND step = %s",
                                  (task["task_id"], step)).fetchone()
                if row is None:
                    cur.execute("INSERT INTO approvals (task_id, step, action) VALUES (%s, %s, %s) "
                                "ON CONFLICT DO NOTHING", (task["task_id"], step, J(action.to_dict())))
            conn.commit()
            return None if row is None or row[0] == "pending" else str(row[0])

        return decide

    def run_task(self, conn: psycopg.Connection[Any], task: dict[str, Any]) -> str:
        spec = RunSpec.model_validate(task["spec"])
        reactor = task["scenario"] == "reactor"
        policy = FakeModelPolicy(make_policy(spec), self.model_url, approval=self.approval(conn, task),
                                 deadline_s=self.deadline if reactor else None)
        store = PgTaskStore(conn, task["task_id"], self.name, task["token"], self.lease, task["tenant"],
                            self.side_effects, self.sink)
        runner = Runner(store, runs_dir=None)  # type: ignore[arg-type]
        hb = Heartbeat(self.dsn, task["task_id"], task["token"], self.lease)
        hb.start()
        try:
            if store.checkpoint(task["task_id"]) is None:
                runner.start(spec, policy)
            else:
                runner.resume(task["task_id"], policy)
            return "done"
        except ParkForApproval:
            self._guarded(conn, task, "UPDATE tasks SET status = 'waiting_approval', lease_owner = NULL, "
                          "lease_expires_at = NULL WHERE task_id = %s", (task["task_id"],))
            return "waiting_approval"
        except ModelUnavailable as e:
            n = int(task["retries"])
            delay = random.uniform(0, min(5.0, 0.25 * 2 ** n))  # full jitter
            self._guarded(conn, task, "UPDATE tasks SET status = 'waiting_retry', retries = retries + 1, "
                          "next_run_at = clock_timestamp() + %s * interval '1 second', lease_owner = NULL, "
                          "lease_expires_at = NULL, error = %s WHERE task_id = %s", (delay, str(e), task["task_id"]))
            return "waiting_retry"
        except TaskCancelled:
            self._guarded(conn, task, "UPDATE tasks SET status = 'cancelled', lease_owner = NULL WHERE task_id = %s",
                          (task["task_id"],))
            return "cancelled"
        except StaleWriter:
            return "stale"
        finally:
            hb.stop()

    def fail(self, conn: psycopg.Connection[Any], task: dict[str, Any], err: str) -> None:
        conn.rollback()
        self._guarded(conn, task, "UPDATE tasks SET failures = failures + 1, error = %s, lease_owner = NULL, "
                      "lease_expires_at = NULL, status = CASE WHEN failures + 1 >= %s THEN 'failed' "
                      "ELSE 'waiting_retry' END, next_run_at = clock_timestamp() + interval '0.5 second' "
                      "WHERE task_id = %s", (err[-500:], MAX_FAILURES, task["task_id"]))

    # ---- the loop ----------------------------------------------------------------------------
    def loop(self, max_idle_s: float | None = None) -> None:
        idle_since = time.monotonic()
        conn: psycopg.Connection[Any] | None = None
        while not self.stopping:
            try:
                if conn is None or conn.closed:
                    conn = connect(self.dsn)
                task = self.claim(conn)
                if task is None:
                    if max_idle_s is not None and time.monotonic() - idle_since > max_idle_s:
                        return
                    time.sleep(self.poll)
                    continue
                idle_since = time.monotonic()
                try:
                    self.run_task(conn, task)
                except LOST_CONNECTION:
                    raise
                except Exception:
                    self.fail(conn, task, traceback.format_exc())
            except LOST_CONNECTION:
                if conn is not None:
                    with contextlib.suppress(psycopg.Error):
                        conn.close()
                conn = None
                time.sleep(0.2)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dsn", default=os.environ.get("HB_PG_DSN"))
    ap.add_argument("--name", required=True)
    ap.add_argument("--model-url", required=True)
    ap.add_argument("--sink-url", default=None)
    ap.add_argument("--lease", type=float, default=3.0)
    ap.add_argument("--side-effects", choices=["outbox", "direct"], default="outbox")
    ap.add_argument("--deadline", type=float, default=1.0, help="reactor: seconds a model call may take")
    args = ap.parse_args()
    w = Worker(args.dsn, args.name, args.model_url, args.lease, side_effects=args.side_effects,
               sink_url=args.sink_url, deadline_s=args.deadline)
    signal.signal(signal.SIGTERM, lambda *_: setattr(w, "stopping", True))
    w.loop()


if __name__ == "__main__":
    main()
