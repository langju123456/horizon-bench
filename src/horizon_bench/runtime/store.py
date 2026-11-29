"""A Store (the interface horizon_bench.runner.Runner writes through) backed by Postgres and fenced per claim.

``save_step`` is the whole durability story in one transaction:

1. lock the task row and compare its fencing token with the one this worker got when it claimed the task: if a
   newer claim exists, this worker is a zombie (it was paused or cut off past its lease) and the step is refused;
2. append the step record and its session events;
3. upsert the snapshot the next claim resumes from (zlib-compressed: a rental snapshot is about 38 KB of JSON);
4. for a step whose tool has an outside effect and succeeded, insert an outbox row keyed ``task:step:tool``
   (``ON CONFLICT DO NOTHING``), so a re-executed step can never queue the effect twice;
5. renew the lease and move ``current_step``.

Either all of it commits or none: a worker killed anywhere leaves the task at its last saved step with exactly the
side effects of the saved steps queued.
"""

from __future__ import annotations

import json
import os
import uuid
import zlib
from typing import Any

import httpx
import psycopg
from psycopg.types.json import Jsonb

from horizon_bench.spec import RunSpec

# rental tools whose success reaches someone outside the agent (a message, a code, an order, a draft for staff)
SIDE_EFFECT_TOOLS = ("reply", "schedule_viewing", "issue_door_code", "create_work_order", "send_payment_reminder",
                     "send_contract", "draft_deposit_settlement", "answer", "escalate", "set_coolant", "set_feed")
CRASH_AFTER_SEND = "HB_RT_CRASH_AFTER_SEND"  # direct mode only: exit after sending, before the step commits


def _clean(x: Any) -> Any:
    """jsonb has no NaN or Infinity: they become null."""
    if isinstance(x, float) and (x != x or x in (float("inf"), float("-inf"))):
        return None
    if isinstance(x, dict):
        return {k: _clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_clean(v) for v in x]
    return x


def J(x: Any) -> Jsonb:
    return Jsonb(_clean(x))


class StaleWriter(RuntimeError):
    """This worker's claim was superseded: its write is refused."""


class TaskCancelled(RuntimeError):
    pass


def side_effect(record: dict[str, Any]) -> bool:
    res = record.get("result")
    ok = not (isinstance(res, dict) and res.get("ok") is False)
    return record.get("tool") in SIDE_EFFECT_TOOLS and ok and not record.get("error")


class PgTaskStore:
    def __init__(self, conn: psycopg.Connection[Any], task_id: str, worker: str, token: int, lease_s: float,
                 tenant: str, side_effects: str = "outbox", sink_url: str | None = None) -> None:
        self.conn, self.task_id, self.worker, self.token, self.lease = conn, task_id, worker, token, lease_s
        self.tenant, self.mode, self.sink = tenant, side_effects, sink_url
        self.snapshot_bytes: list[tuple[int, int]] = []

    # ---- reads -------------------------------------------------------------------------------
    def _one(self, sql: str, *params: Any) -> Any:
        with self.conn.cursor() as cur:
            row = cur.execute(sql, params).fetchone()
        self.conn.commit()
        return row

    def spec(self, run_id: str) -> RunSpec:
        row = self._one("SELECT spec FROM tasks WHERE task_id = %s", run_id)
        if row is None:
            raise KeyError(run_id)
        return RunSpec.model_validate(row[0])

    def status(self, run_id: str) -> str | None:
        row = self._one("SELECT status FROM tasks WHERE task_id = %s", run_id)
        return None if row is None else ("done" if row[0] == "done" else "running")

    def verdict(self, run_id: str) -> dict[str, Any] | None:
        row = self._one("SELECT verdict FROM tasks WHERE task_id = %s", run_id)
        return row[0] if row else None

    def checkpoint(self, run_id: str) -> dict[str, Any] | None:
        row = self._one("SELECT state FROM task_snapshots WHERE task_id = %s", run_id)
        return json.loads(zlib.decompress(row[0])) if row else None

    def records(self, run_id: str) -> list[dict[str, Any]]:
        with self.conn.cursor() as cur:
            rows = cur.execute("SELECT record FROM task_steps WHERE task_id = %s ORDER BY step", (run_id,)).fetchall()
        self.conn.commit()
        return [r[0] for r in rows]

    def events(self, run_id: str, upto_step: int | None = None) -> list[tuple[int, dict[str, Any]]]:
        with self.conn.cursor() as cur:
            rows = cur.execute("SELECT step, event FROM task_events WHERE task_id = %s AND step <= %s "
                               "ORDER BY step, idx", (run_id, upto_step if upto_step is not None else 1 << 30))
            out = [(r[0], r[1]) for r in rows.fetchall()]
        self.conn.commit()
        return out

    # ---- writes ------------------------------------------------------------------------------
    def create_run(self, spec: RunSpec, overwrite: bool = False) -> None:
        """The task row already exists (the API or the suite created it); nothing to do."""

    def _fence(self, cur: psycopg.Cursor[Any], step: int) -> None:
        row = cur.execute("SELECT fencing_token, cancel_requested FROM tasks WHERE task_id = %s FOR UPDATE",
                          (self.task_id,)).fetchone()
        if row is None or row[0] != self.token:
            current = row[0] if row else -1
            self.conn.rollback()
            with psycopg.connect(self.conn.info.dsn, autocommit=True) as side:
                side.execute("INSERT INTO stale_writes (task_id, worker, token, current_token, step) "
                             "VALUES (%s, %s, %s, %s, %s)", (self.task_id, self.worker, self.token, current, step))
            raise StaleWriter(f"{self.worker} holds token {self.token}, task {self.task_id} is at {current}")
        if row[1]:
            self.conn.rollback()
            raise TaskCancelled(self.task_id)

    def save_step(self, run_id: str, record: dict[str, Any], checkpoint: dict[str, Any],
                  events: list[dict[str, Any]] | None = None) -> None:
        step = int(record["step"])
        effect = side_effect(record)
        if effect and self.mode == "direct":  # the control arm: send now, no key that survives a retry
            assert self.sink is not None
            httpx.post(self.sink.rstrip("/") + "/sink", timeout=5,
                       json={"key": str(uuid.uuid4()), "task_id": self.task_id, "step": step,
                             "tool": record["tool"], "args": record["args"], "tenant": self.tenant})
            if os.environ.get(CRASH_AFTER_SEND) == str(step):
                os._exit(137)  # crashed after the effect left, before the step was saved
        raw = json.dumps(checkpoint, separators=(",", ":")).encode()
        packed = zlib.compress(raw, 6)
        self.snapshot_bytes.append((len(raw), len(packed)))
        with self.conn.cursor() as cur:
            self._fence(cur, step)
            cur.execute("INSERT INTO task_steps (task_id, step, record, worker, fencing_token) "
                        "VALUES (%s, %s, %s, %s, %s)", (self.task_id, step, J(record), self.worker, self.token))
            for idx, ev in enumerate(events or []):
                cur.execute("INSERT INTO task_events (task_id, step, idx, event) VALUES (%s, %s, %s, %s)",
                            (self.task_id, step, idx, J(ev)))
            cur.execute("INSERT INTO task_snapshots (task_id, step, state, raw_bytes) VALUES (%s, %s, %s, %s) "
                        "ON CONFLICT (task_id) DO UPDATE SET step = EXCLUDED.step, state = EXCLUDED.state, "
                        "raw_bytes = EXCLUDED.raw_bytes", (self.task_id, step, packed, len(raw)))
            if effect and self.mode == "outbox":
                key = f"{self.task_id}:{step}:{record['tool']}"
                cur.execute("INSERT INTO outbox (task_id, step, tool, payload, idempotency_key) "
                            "VALUES (%s, %s, %s, %s, %s) ON CONFLICT (idempotency_key) DO NOTHING",
                            (self.task_id, step, record["tool"],
                             J({"task_id": self.task_id, "step": step, "tool": record["tool"],
                                    "args": record["args"], "tenant": self.tenant}), key))
            cur.execute("UPDATE tasks SET current_step = %s, lease_expires_at = clock_timestamp() + %s * "
                        "interval '1 second' WHERE task_id = %s", (step + 1, self.lease, self.task_id))
        self.conn.commit()

    def finish_run(self, run_id: str, verdict: dict[str, Any]) -> None:
        with self.conn.cursor() as cur:
            self._fence(cur, -1)
            cur.execute("UPDATE tasks SET status = 'done', verdict = %s, finished_at = clock_timestamp(), "
                        "lease_owner = NULL, lease_expires_at = NULL WHERE task_id = %s",
                        (J(verdict), self.task_id))
            cur.execute("INSERT INTO audit_log (actor, task_id, action, detail) VALUES (%s, %s, 'done', %s)",
                        (self.worker, self.task_id, J({"success": verdict.get("success")})))
        self.conn.commit()
