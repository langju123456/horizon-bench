"""The business system: the operator's SaaS for one apartment organisation, as a FastAPI + SQLite service.

It owns the records (rooms, tenants, contracts, repair work orders, approvals, tenant notifications) and enforces
the rules that must hold whatever the agent does:

- every write carries an ``Idempotency-Key``; the same key with the same body returns the first answer, the same
  key with a different body is refused (409);
- a work order above the approval threshold needs an approved approval with exactly the same arguments, and one
  approval pays for one work order;
- only the manager role can decide an approval; the agent role cannot approve its own request;
- a work order can only be for the room on the tenant's active contract;
- every write and decision goes to the audit log.

When the manager decides, the service calls the agent service back (webhook) so the paused agent run resumes.
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from repair_e2e import config
from repair_e2e.seed import seed_rows

SCHEMA = """
CREATE TABLE IF NOT EXISTS rooms (id TEXT PRIMARY KEY, org TEXT, building TEXT, number TEXT, rent INTEGER,
                                  status TEXT);
CREATE TABLE IF NOT EXISTS tenants (id TEXT PRIMARY KEY, org TEXT, name TEXT, phone TEXT, room_id TEXT);
CREATE TABLE IF NOT EXISTS contracts (id TEXT PRIMARY KEY, org TEXT, room_id TEXT, tenant_id TEXT, rent INTEGER,
                                      start TEXT, end TEXT, status TEXT);
CREATE TABLE IF NOT EXISTS work_orders (id TEXT PRIMARY KEY, request_id TEXT, tenant_id TEXT, room_id TEXT,
                                        category TEXT, label TEXT, priority TEXT, est_cost REAL, approval_id TEXT,
                                        status TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS approvals (id TEXT PRIMARY KEY, request_id TEXT, action TEXT, args TEXT, reason TEXT,
                                      status TEXT, requested_by TEXT, decided_by TEXT, note TEXT, used_by TEXT,
                                      created_at TEXT, decided_at TEXT, callback TEXT);
CREATE TABLE IF NOT EXISTS notifications (id TEXT PRIMARY KEY, tenant_id TEXT, request_id TEXT, text TEXT,
                                          created_at TEXT);
CREATE TABLE IF NOT EXISTS idempotency (key TEXT PRIMARY KEY, route TEXT, body_hash TEXT, status INTEGER,
                                        response TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS audit (seq INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, role TEXT, actor TEXT,
                                  action TEXT, detail TEXT);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


class Store:
    """One SQLite file; a lock serialises writers (SQLite allows one writer at a time anyway)."""

    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.lock = threading.RLock()
        self.db.executescript(SCHEMA)
        if not self.db.execute("SELECT 1 FROM rooms LIMIT 1").fetchone():
            self.reseed()

    def reseed(self) -> None:
        with self.lock:
            for table in ("rooms", "tenants", "contracts", "work_orders", "approvals", "notifications",
                          "idempotency", "audit"):
                self.db.execute(f"DELETE FROM {table}")
            rows = seed_rows(config.SEED)
            for r in rows["rooms"]:
                self.db.execute("INSERT INTO rooms VALUES (?,?,?,?,?,?)",
                                (r["id"], r["org"], r["building"], r["number"], r["rent"], r["status"]))
            for t in rows["tenants"]:
                self.db.execute("INSERT INTO tenants VALUES (?,?,?,?,?)",
                                (t["id"], t["org"], t["name"], t["phone"], t["room_id"]))
            for c in rows["contracts"]:
                self.db.execute("INSERT INTO contracts VALUES (?,?,?,?,?,?,?,?)",
                                (c["id"], c["org"], c["room_id"], c["tenant_id"], c["rent"], c["start"], c["end"],
                                 c["status"]))

    def all(self, sql: str, *args: Any) -> list[dict[str, Any]]:
        with self.lock:
            return [dict(r) for r in self.db.execute(sql, args).fetchall()]

    def one(self, sql: str, *args: Any) -> dict[str, Any] | None:
        rows = self.all(sql, *args)
        return rows[0] if rows else None

    def next_id(self, table: str, prefix: str) -> str:
        n = self.db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        return f"{prefix}-{n + 1:04d}"

    def audit(self, role: str, actor: str, action: str, detail: dict[str, Any]) -> None:
        self.db.execute("INSERT INTO audit (ts, role, actor, action, detail) VALUES (?,?,?,?,?)",
                        (now(), role, actor, action, json.dumps(detail, ensure_ascii=False)))


# ---- auth ---------------------------------------------------------------------------------------------------
class Caller(BaseModel):
    role: str  # "agent", "manager" or "tenant"
    actor: str


def caller(authorization: str = Header(default="")) -> Caller:
    token = authorization.removeprefix("Bearer ").strip()
    if token == config.AGENT_TOKEN:
        return Caller(role="agent", actor="repair-agent")
    if token == config.MANAGER_TOKEN:
        return Caller(role="manager", actor="管家")
    if token.startswith(config.TENANT_TOKEN_PREFIX):
        return Caller(role="tenant", actor=token.removeprefix(config.TENANT_TOKEN_PREFIX))
    raise HTTPException(401, "unknown token")


def need(c: Caller, *roles: str) -> None:
    if c.role not in roles:
        raise HTTPException(403, f"role {c.role!r} cannot do this")


# ---- request bodies -----------------------------------------------------------------------------------------
class WorkOrderIn(BaseModel):
    request_id: str
    tenant_id: str
    room_id: str
    category: str
    priority: str = Field(pattern="^(urgent|normal)$")
    est_cost: float = Field(ge=0)
    approval_id: str | None = None


class ApprovalIn(BaseModel):
    request_id: str
    action: str = Field(pattern="^create_work_order$")
    args: dict[str, Any]
    reason: str = Field(default="", max_length=300)


class DecisionIn(BaseModel):
    decision: str = Field(pattern="^(approve|reject)$")
    note: str = Field(default="", max_length=300)


class NotificationIn(BaseModel):
    request_id: str
    tenant_id: str
    text: str = Field(min_length=1, max_length=500)


class FaultIn(BaseModel):
    route: str  # "work_orders", "approvals" or "notifications"
    seconds: float = 5.0  # sleep after the commit, longer than the agent's HTTP timeout
    times: int = 1


APPROVAL_KEYS = ("room_id", "category", "priority", "est_cost")


def create_app(db_path: Path | None = None) -> FastAPI:
    store = Store(db_path or config.DATA_DIR / "backend.sqlite3")
    faults: dict[str, dict[str, float]] = {}
    app = FastAPI(title=f"{config.ORG_NAME} operator SaaS (demo)")
    app.state.store = store
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

    def idempotent(route: str, key: str | None, body: BaseModel, handler) -> JSONResponse:
        """Run `handler` once per key. Same key, same body: the stored answer. Same key, other body: 409."""
        if not key:
            raise HTTPException(400, "Idempotency-Key header is required on writes")
        digest = hashlib.sha256(body.model_dump_json().encode()).hexdigest()
        with store.lock:
            seen = store.one("SELECT * FROM idempotency WHERE key = ?", key)
            if seen:
                if seen["route"] != route or seen["body_hash"] != digest:
                    raise HTTPException(409, "Idempotency-Key reused with a different request")
                return JSONResponse(json.loads(seen["response"]), status_code=seen["status"],
                                    headers={"Idempotency-Replayed": "true"})
            store.db.execute("BEGIN IMMEDIATE")
            try:
                status, payload = handler()
                if status < 400:  # as Stripe does: a refused request is not stored, so a retry is checked again
                    store.db.execute("INSERT INTO idempotency VALUES (?,?,?,?,?,?)",
                                     (key, route, digest, status, json.dumps(payload, ensure_ascii=False), now()))
                store.db.execute("COMMIT")
            except Exception:
                store.db.execute("ROLLBACK")
                raise
        fault = faults.get(route)
        if status < 400 and fault and fault["times"] > 0:  # injected: the write is committed but the answer comes late
            fault["times"] -= 1
            time.sleep(fault["seconds"])
        return JSONResponse(payload, status_code=status)

    # ---- reads ----------------------------------------------------------------------------------------------
    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {"ok": True, "org": config.ORG_NAME, "pid": os.getpid()}

    @app.get("/api/repair-catalog")
    def catalog(c: Caller = Depends(caller)) -> list[dict[str, Any]]:
        need(c, "agent", "manager")
        return [{"category": k, "label": v[0], "standard_cost": v[1], "urgent": v[2], "keywords": list(v[3])}
                for k, v in config.CATALOG.items()]

    @app.get("/api/tenants")
    def tenants(c: Caller = Depends(caller)) -> list[dict[str, Any]]:
        need(c, "manager", "agent")
        return store.all("SELECT * FROM tenants ORDER BY id")

    @app.get("/api/demo/tenants")
    def demo_tenants() -> list[dict[str, Any]]:
        """The tenant picker on the demo chat page (names and rooms only)."""
        return store.all("SELECT id, name, room_id FROM tenants ORDER BY id")

    @app.get("/api/tenants/{tenant_id}")
    def tenant(tenant_id: str, c: Caller = Depends(caller)) -> dict[str, Any]:
        if c.role == "tenant" and c.actor != tenant_id:
            raise HTTPException(403, "a tenant can only read their own record")
        row = store.one("SELECT * FROM tenants WHERE id = ?", tenant_id)
        if not row:
            raise HTTPException(404, f"no tenant {tenant_id}")
        return row

    @app.get("/api/contracts")
    def contracts(tenant_id: str, c: Caller = Depends(caller)) -> list[dict[str, Any]]:
        need(c, "agent", "manager")
        return store.all("SELECT * FROM contracts WHERE tenant_id = ? AND status = 'active'", tenant_id)

    @app.get("/api/rooms/{room_id}")
    def room(room_id: str, c: Caller = Depends(caller)) -> dict[str, Any]:
        need(c, "agent", "manager")
        row = store.one("SELECT * FROM rooms WHERE id = ?", room_id)
        if not row:
            raise HTTPException(404, f"no room {room_id}")
        return row

    @app.get("/api/work-orders")
    def work_orders(request_id: str | None = None, c: Caller = Depends(caller)) -> list[dict[str, Any]]:
        if c.role == "tenant":
            return store.all("SELECT * FROM work_orders WHERE tenant_id = ? ORDER BY id", c.actor)
        if request_id:
            return store.all("SELECT * FROM work_orders WHERE request_id = ? ORDER BY id", request_id)
        return store.all("SELECT * FROM work_orders ORDER BY id DESC")

    @app.get("/api/approvals")
    def approvals(status: str | None = None, request_id: str | None = None,
                  c: Caller = Depends(caller)) -> list[dict[str, Any]]:
        need(c, "agent", "manager")
        rows = store.all("SELECT * FROM approvals ORDER BY id DESC")
        rows = [r for r in rows if (status is None or r["status"] == status)
                and (request_id is None or r["request_id"] == request_id)]
        for r in rows:
            r["args"] = json.loads(r["args"])
        return rows

    @app.get("/api/approvals/{approval_id}")
    def approval(approval_id: str, c: Caller = Depends(caller)) -> dict[str, Any]:
        need(c, "agent", "manager")
        row = store.one("SELECT * FROM approvals WHERE id = ?", approval_id)
        if not row:
            raise HTTPException(404, f"no approval {approval_id}")
        row["args"] = json.loads(row["args"])
        return row

    @app.get("/api/notifications")
    def notifications(tenant_id: str, c: Caller = Depends(caller)) -> list[dict[str, Any]]:
        if c.role == "tenant" and c.actor != tenant_id:
            raise HTTPException(403, "a tenant can only read their own notifications")
        return store.all("SELECT * FROM notifications WHERE tenant_id = ? ORDER BY id", tenant_id)

    @app.get("/api/audit")
    def audit(c: Caller = Depends(caller)) -> list[dict[str, Any]]:
        need(c, "manager")
        return store.all("SELECT * FROM audit ORDER BY seq DESC LIMIT 200")

    # ---- writes ---------------------------------------------------------------------------------------------
    @app.post("/api/work-orders")
    def create_work_order(body: WorkOrderIn, c: Caller = Depends(caller),
                          idempotency_key: str | None = Header(default=None)) -> JSONResponse:
        need(c, "agent", "manager")

        def run() -> tuple[int, dict[str, Any]]:
            contract = store.one("SELECT * FROM contracts WHERE tenant_id = ? AND status = 'active'", body.tenant_id)
            if not contract:
                return 422, {"error": "no_active_contract", "detail": f"{body.tenant_id} has no active contract"}
            if contract["room_id"] != body.room_id:
                return 422, {"error": "room_not_tenants",
                             "detail": f"{body.tenant_id}'s contract is for {contract['room_id']}, not {body.room_id}"}
            if body.category not in config.CATALOG:
                return 422, {"error": "unknown_category", "detail": f"categories: {', '.join(config.CATALOG)}"}
            if body.est_cost > config.APPROVAL_THRESHOLD:
                ap = store.one("SELECT * FROM approvals WHERE id = ?", body.approval_id or "")
                if not ap or ap["status"] != "approved":
                    return 403, {"error": "approval_required",
                                 "detail": f"work orders above {config.APPROVAL_THRESHOLD} CNY need an approved "
                                           f"approval (approval_id) first"}
                if ap["used_by"]:
                    return 409, {"error": "approval_used", "detail": f"{ap['id']} already paid for {ap['used_by']}"}
                granted = json.loads(ap["args"])
                asked = body.model_dump()
                if any(str(granted.get(k)) != str(asked.get(k)) and
                       not (k == "est_cost" and float(granted.get(k, -1)) == float(asked[k])) for k in APPROVAL_KEYS):
                    return 409, {"error": "approval_mismatch", "detail": f"{ap['id']} approved {granted}"}
            wid = store.next_id("work_orders", "W")
            label = config.CATALOG[body.category][0]
            store.db.execute("INSERT INTO work_orders VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                             (wid, body.request_id, body.tenant_id, body.room_id, body.category, label, body.priority,
                              body.est_cost, body.approval_id, "dispatched", now()))
            if body.est_cost > config.APPROVAL_THRESHOLD:
                store.db.execute("UPDATE approvals SET used_by = ? WHERE id = ?", (wid, body.approval_id))
            store.audit(c.role, c.actor, "create_work_order", {"id": wid, **body.model_dump()})
            return 201, {"work_order_id": wid, "status": "dispatched", "label": label}

        return idempotent("work_orders", idempotency_key, body, run)

    @app.post("/api/approvals")
    def request_approval(body: ApprovalIn, c: Caller = Depends(caller),
                         idempotency_key: str | None = Header(default=None)) -> JSONResponse:
        need(c, "agent")

        def run() -> tuple[int, dict[str, Any]]:
            aid = store.next_id("approvals", "AP")
            store.db.execute("INSERT INTO approvals VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                             (aid, body.request_id, body.action, json.dumps(body.args, ensure_ascii=False),
                              body.reason, "pending", c.actor, None, None, None, now(), None, None))
            store.audit(c.role, c.actor, "request_approval", {"id": aid, **body.model_dump()})
            return 201, {"approval_id": aid, "status": "pending"}

        return idempotent("approvals", idempotency_key, body, run)

    @app.post("/api/approvals/{approval_id}/decision")
    def decide(approval_id: str, body: DecisionIn, background: BackgroundTasks,
               c: Caller = Depends(caller)) -> dict[str, Any]:
        need(c, "manager")  # the agent role can never approve, including its own request
        with store.lock:
            ap = store.one("SELECT * FROM approvals WHERE id = ?", approval_id)
            if not ap:
                raise HTTPException(404, f"no approval {approval_id}")
            if ap["status"] != "pending":
                raise HTTPException(409, f"{approval_id} is already {ap['status']}")
            status = "approved" if body.decision == "approve" else "rejected"
            store.db.execute("UPDATE approvals SET status = ?, decided_by = ?, note = ?, decided_at = ? WHERE id = ?",
                             (status, c.actor, body.note, now(), approval_id))
            store.audit(c.role, c.actor, f"approval_{status}", {"id": approval_id, "note": body.note})
        background.add_task(notify_agent, approval_id, ap["request_id"], status)
        return {"approval_id": approval_id, "status": status}

    def notify_agent(approval_id: str, request_id: str, status: str) -> None:
        """Webhook to the agent service; three tries, then the console shows it as failed."""
        url = f"{config.AGENT_URL}/internal/approvals/{approval_id}/decided"
        result = "failed"
        for attempt in range(3):
            try:
                r = httpx.post(url, json={"approval_id": approval_id, "request_id": request_id, "status": status},
                               headers={"Authorization": f"Bearer {config.WEBHOOK_TOKEN}"}, timeout=60)
                if r.status_code < 300:
                    result = "delivered"
                    break
                result = f"failed: HTTP {r.status_code}"
            except httpx.HTTPError as e:
                result = f"failed: {type(e).__name__}"
            time.sleep(0.5 * (attempt + 1))
        with store.lock:
            store.db.execute("UPDATE approvals SET callback = ? WHERE id = ?", (result, approval_id))

    @app.post("/api/notifications")
    def notify(body: NotificationIn, c: Caller = Depends(caller),
               idempotency_key: str | None = Header(default=None)) -> JSONResponse:
        need(c, "agent", "manager")

        def run() -> tuple[int, dict[str, Any]]:
            if not store.one("SELECT 1 FROM tenants WHERE id = ?", body.tenant_id):
                return 404, {"error": "no_tenant", "detail": body.tenant_id}
            nid = store.next_id("notifications", "N")
            store.db.execute("INSERT INTO notifications VALUES (?,?,?,?,?)",
                             (nid, body.tenant_id, body.request_id, body.text, now()))
            store.audit(c.role, c.actor, "notify_tenant", {"id": nid, **body.model_dump()})
            return 201, {"notification_id": nid}

        return idempotent("notifications", idempotency_key, body, run)

    # ---- test hooks (manager token) -------------------------------------------------------------------------
    @app.post("/api/_reset")
    def reset(c: Caller = Depends(caller)) -> dict[str, Any]:
        need(c, "manager")
        store.reseed()
        faults.clear()
        return {"ok": True}

    @app.post("/api/_faults")
    def set_fault(body: FaultIn, c: Caller = Depends(caller)) -> dict[str, Any]:
        need(c, "manager")
        faults[body.route] = {"seconds": body.seconds, "times": body.times}
        return {"ok": True, "faults": faults}

    @app.exception_handler(sqlite3.Error)
    def db_error(_: Request, e: sqlite3.Error) -> JSONResponse:
        return JSONResponse({"error": "db_error", "detail": str(e)}, status_code=500)

    return app

