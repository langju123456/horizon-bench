"""The HTTP surface of backend A (stage v3): create a task, read it, decide an approval, cancel.

* ``POST /v1/tasks`` needs an ``Idempotency-Key`` header. The key is unique per tenant in the tasks table, so a
  client that retries after a lost response gets the same task back (200) instead of a second one (201). The same
  key with a different body is refused (409).
* ``GET /v1/tasks/{id}``: status, step, verdict, and the approvals with their versions.
* ``POST /v1/tasks/{id}/approvals/{step}`` needs ``If-Match: <version>``. The decision applies only if the approval
  is still at that version and pending (optimistic concurrency): two reviewers deciding at once cannot both win; the
  loser gets 412 with the current version. The decided task is claimable at once (the worker's claim query picks up
  a parked task whose approvals are all decided), so the API does not have to requeue it.
* ``POST /v1/tasks/{id}/cancel``: a task nobody holds is cancelled at once; a running one at its next step (the
  store's fenced write sees ``cancel_requested``).

The tenant comes from the ``X-Tenant`` header, a stand-in for the tenant an auth layer would put on the request.
The API connects as the unprivileged app role, like the workers.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any, Literal

import psycopg
from fastapi import FastAPI, Header, HTTPException, Response
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from horizon_bench.runtime.db import connect
from horizon_bench.runtime.suite import reactor_spec, rental_spec

HARNESS_VERSION = "t14-v1"


class TaskIn(BaseModel):
    scenario: Literal["rental", "reactor"] = "rental"
    seed: int = Field(0, ge=0)
    horizon: int | None = Field(None, ge=1, le=500)
    priority: int = 0


class Decision(BaseModel):
    decision: Literal["approved", "rejected"]
    by: str = Field(..., min_length=1, max_length=200)


def request_hash(body: TaskIn) -> str:
    return hashlib.sha256(json.dumps(body.model_dump(), sort_keys=True).encode()).hexdigest()[:16]


def create_app(dsn: str) -> FastAPI:
    app = FastAPI(title="horizon-bench runtime (backend A)", version="v3")

    @contextmanager
    def db() -> Iterator[psycopg.Connection[Any]]:
        conn = connect(dsn)
        try:
            yield conn
        finally:
            conn.close()

    def task_view(conn: psycopg.Connection[Any], tenant: str, tid: str) -> dict[str, Any]:
        row = conn.execute("SELECT task_id, scenario, status, current_step, verdict, error, claims, takeovers, "
                           "retries, failures, cancel_requested, created_at, finished_at FROM tasks "
                           "WHERE task_id = %s AND tenant_id = %s", (tid, tenant)).fetchone()
        if row is None:
            raise HTTPException(404, "no such task for this tenant")
        keys = ["task_id", "scenario", "status", "current_step", "verdict", "error", "claims", "takeovers",
                "retries", "failures", "cancel_requested", "created_at", "finished_at"]
        out = dict(zip(keys, row, strict=True))
        out["error"] = (out["error"] or "")[-300:] or None
        for k in ("created_at", "finished_at"):
            out[k] = out[k].isoformat() if out[k] else None
        out["approvals"] = [{"step": s, "status": st, "version": v, "action": a, "decided_by": by}
                            for s, st, v, a, by in conn.execute(
                                "SELECT step, status, version, action, decided_by FROM approvals WHERE task_id = %s "
                                "ORDER BY step", (tid,)).fetchall()]
        conn.commit()
        return out

    @app.post("/v1/tasks", status_code=201)
    def create_task(body: TaskIn, response: Response, x_tenant: str = Header(...),
                    idempotency_key: str = Header(..., min_length=8, max_length=200)) -> dict[str, Any]:
        tid = f"t14-{body.scenario}-{uuid.uuid4().hex[:16]}"
        spec = (rental_spec(tid, body.seed, body.horizon or 16) if body.scenario == "rental"
                else reactor_spec(tid, body.seed, body.horizon or 30))
        digest = request_hash(body)
        with db() as conn:
            row = conn.execute(
                "INSERT INTO tasks (task_id, tenant_id, scenario, spec, harness_version, idempotency_key, "
                "request_hash, priority) VALUES (%s, %s, %s, %s, %s, %s, %s, %s) "
                "ON CONFLICT (tenant_id, idempotency_key) DO NOTHING RETURNING task_id",
                (tid, x_tenant, body.scenario, Jsonb(spec.model_dump()), HARNESS_VERSION, idempotency_key, digest,
                 body.priority)).fetchone()
            conn.commit()
            if row is None:  # the key was used before: the same request gets the same task back
                old = conn.execute("SELECT task_id, request_hash FROM tasks WHERE tenant_id = %s AND "
                                   "idempotency_key = %s", (x_tenant, idempotency_key)).fetchone()
                conn.commit()
                if old is None:
                    raise HTTPException(500, "idempotency conflict without a row")
                if old[1] != digest:
                    raise HTTPException(409, "Idempotency-Key already used with a different request")
                response.status_code = 200
                return task_view(conn, x_tenant, old[0])
            return task_view(conn, x_tenant, tid)

    @app.get("/v1/tasks/{tid}")
    def get_task(tid: str, x_tenant: str = Header(...)) -> dict[str, Any]:
        with db() as conn:
            return task_view(conn, x_tenant, tid)

    @app.post("/v1/tasks/{tid}/approvals/{step}")
    def decide(tid: str, step: int, body: Decision, response: Response, x_tenant: str = Header(...),
               if_match: str = Header(...)) -> dict[str, Any]:
        try:
            version = int(if_match.strip('"W/'))
        except ValueError as e:
            raise HTTPException(400, "If-Match must be the approval's version") from e
        with db() as conn:
            task_view(conn, x_tenant, tid)  # 404 for another tenant's task
            row = conn.execute("UPDATE approvals SET status = %s, decided_by = %s, decided_at = clock_timestamp(), "
                               "version = version + 1 WHERE task_id = %s AND step = %s AND version = %s AND "
                               "status = 'pending' RETURNING version", (body.decision, body.by, tid, step, version)
                               ).fetchone()
            if row is None:
                conn.rollback()
                cur = conn.execute("SELECT status, version FROM approvals WHERE task_id = %s AND step = %s",
                                   (tid, step)).fetchone()
                conn.commit()
                if cur is None:
                    raise HTTPException(404, "no approval at this step")
                raise HTTPException(412, {"reason": "stale version or already decided", "status": cur[0],
                                          "version": cur[1]})
            conn.execute("INSERT INTO audit_log (task_id, actor, action, detail) VALUES (%s, %s, %s, %s)",
                         (tid, body.by, f"approval {body.decision}", Jsonb({"step": step, "version": row[0]})))
            conn.commit()
            response.headers["ETag"] = f'"{row[0]}"'
            return task_view(conn, x_tenant, tid)

    @app.post("/v1/tasks/{tid}/cancel", status_code=202)
    def cancel(tid: str, x_tenant: str = Header(...)) -> dict[str, Any]:
        with db() as conn:
            task_view(conn, x_tenant, tid)
            conn.execute("UPDATE tasks SET cancel_requested = true, status = CASE WHEN status IN ('queued', "
                         "'waiting_retry', 'waiting_approval') THEN 'cancelled' ELSE status END, finished_at = CASE "
                         "WHEN status IN ('queued', 'waiting_retry', 'waiting_approval') THEN clock_timestamp() "
                         "ELSE finished_at END WHERE task_id = %s AND tenant_id = %s", (tid, x_tenant))
            conn.commit()
            return task_view(conn, x_tenant, tid)

    return app
