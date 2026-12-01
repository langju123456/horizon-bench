"""External providers the business system depends on, as one separate process with fault switches:

- a messaging gateway (SMS / IM push to a tenant's or a lead's phone, alerts to staff): ``POST /gateway/send`` with
  a ``message_id``; ``GET /gateway/messages/{id}`` tells whether a message went out;
- a repair vendor: ``POST /vendor/dispatch`` assigns a worker to a work order; ``POST /vendor/cancel`` takes it back.

Faults (``POST /_faults``): ``gateway_down`` (503 for N calls), ``ack_lost`` (the message is sent, then the answer
comes after the caller's timeout), ``no_dedup`` (the provider does not deduplicate by message id, as many SMS
providers don't), ``vendor_down`` (dispatch fails N times).
"""

from __future__ import annotations

import os
import threading
import time
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel


class SendIn(BaseModel):
    message_id: str
    org: str
    to_role: str
    to: str | None = None
    text: str


class DispatchIn(BaseModel):
    work_order_id: str
    org: str
    category: str
    room_id: str


class FaultIn(BaseModel):
    gateway_down: int = 0
    ack_lost: int = 0
    ack_delay_s: float = 4.0
    no_dedup: bool = False
    vendor_down: int = 0


def create_app() -> FastAPI:
    app = FastAPI(title="external providers (messaging gateway + repair vendor)")
    lock = threading.Lock()
    sent: list[dict[str, Any]] = []  # every delivery, duplicates included: what reached phones
    dispatched: dict[str, dict[str, Any]] = {}
    faults = FaultIn()
    workers = {"org_a": ["WK-A1", "WK-A2"], "org_b": ["WK-B1", "WK-B2"], "org_c": ["WK-C1", "WK-C2"]}
    app.state.sent = sent

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {"ok": True, "pid": os.getpid()}

    @app.post("/_faults")
    def set_faults(body: FaultIn) -> dict[str, Any]:
        nonlocal faults
        faults = body
        return faults.model_dump()

    @app.post("/_reset")
    def reset() -> dict[str, Any]:
        nonlocal faults
        with lock:
            sent.clear()
            dispatched.clear()
        faults = FaultIn()
        return {"ok": True}

    @app.post("/gateway/send")
    def send(body: SendIn) -> dict[str, Any]:
        with lock:
            if faults.gateway_down > 0:
                faults.gateway_down -= 1
                raise HTTPException(503, "gateway unavailable")
            already = any(m["message_id"] == body.message_id for m in sent)
            if not already or faults.no_dedup:
                sent.append({**body.model_dump(), "at": time.time()})
            delay = 0.0
            if faults.ack_lost > 0:
                faults.ack_lost -= 1
                delay = faults.ack_delay_s
        if delay:
            time.sleep(delay)  # delivered; the caller times out before it hears so
        return {"message_id": body.message_id, "status": "sent", "duplicate": already}

    @app.get("/gateway/messages/{message_id}")
    def status(message_id: str) -> dict[str, Any]:
        with lock:
            hits = [m for m in sent if m["message_id"] == message_id]
        if not hits:
            raise HTTPException(404, "not sent")
        return {"message_id": message_id, "status": "sent", "copies": len(hits)}

    @app.get("/gateway/messages")
    def messages(to: str | None = None) -> list[dict[str, Any]]:
        with lock:
            return [m for m in sent if to is None or m["to"] == to]

    @app.post("/vendor/dispatch")
    def dispatch(body: DispatchIn) -> dict[str, Any]:
        with lock:
            if faults.vendor_down > 0:
                faults.vendor_down -= 1
                raise HTTPException(503, "vendor system unavailable")
            if body.work_order_id not in dispatched:  # idempotent on the work order
                pool = workers.get(body.org) or ["WK-X"]
                dispatched[body.work_order_id] = {"worker_id": pool[len(dispatched) % len(pool)], "active": True}
            return {"work_order_id": body.work_order_id, **dispatched[body.work_order_id]}

    @app.post("/vendor/cancel")
    def cancel(body: DispatchIn) -> dict[str, Any]:
        with lock:
            if body.work_order_id in dispatched:
                dispatched[body.work_order_id]["active"] = False
        return {"work_order_id": body.work_order_id, "cancelled": True}

    return app
