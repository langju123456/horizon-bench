"""The business system: the operator's SaaS (rooms, contracts, bills, work orders, approvals, settlements, viewings,
door codes, messages) as a FastAPI + SQLite service, for three operators (orgs) at once.

It enforces the rules that must hold whatever the agent does:

- auth: every caller carries a signed token with role, subject and org; every row belongs to an org and another
  org's rows answer 404; an agent token issued for one requester can only touch that requester's records;
- every write carries an ``Idempotency-Key``: same key and body, the first answer; same key, other body, 409;
- money: a work order above the approval line needs an approved, still-valid approval with the same arguments,
  one approval per order; a deposit settlement may only deduct items with evidence (an inspection item or an unpaid
  bill of that contract, never more than it says); only finance pays out, once, after every approval tier;
- approvals are decided only by the tier that owns them (管家, or the store manager after a timeout or above the
  second line); the agent role can never decide one; an approval is re-validated when it is used (request
  cancelled, contract ended, price changed);
- side effects across services: a work order is a saga (create, then dispatch to the vendor; if dispatch fails the
  order is cancelled and the approval released); every message to a person is written in the same transaction as
  the state it reports (transactional outbox) and delivered by a background loop that reads the gateway's status
  before any resend; viewing slots are unique per room and hour (a concurrent booking gets 409 with the free hours);
  work-order status changes carry a version (optimistic concurrency);
- every write and decision goes to the audit log.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import random
import sqlite3
import threading
import time
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from repair_e2e import config, egress
from repair_e2e.auth import AuthError, Caller, bearer, mint, verify
from repair_e2e.effects import EFFECTS
from repair_e2e.seed import seed_rows

SCHEMA = """
CREATE TABLE IF NOT EXISTS rooms (id TEXT PRIMARY KEY, org TEXT, building TEXT, number TEXT, rent INTEGER,
                                  deposit INTEGER, status TEXT);
CREATE TABLE IF NOT EXISTS tenants (id TEXT PRIMARY KEY, org TEXT, name TEXT, phone TEXT, room_id TEXT);
CREATE TABLE IF NOT EXISTS contracts (id TEXT PRIMARY KEY, org TEXT, room_id TEXT, tenant_id TEXT, rent INTEGER,
                                      deposit INTEGER, start TEXT, end TEXT, status TEXT, late_fee_rate REAL);
CREATE TABLE IF NOT EXISTS bills (id TEXT PRIMARY KEY, org TEXT, contract_id TEXT, month TEXT, rent INTEGER,
                                  utilities INTEGER, late_fee INTEGER, total INTEGER, status TEXT);
CREATE TABLE IF NOT EXISTS inspections (id TEXT PRIMARY KEY, org TEXT, contract_id TEXT, date TEXT, items TEXT);
CREATE TABLE IF NOT EXISTS catalog (category TEXT PRIMARY KEY, label TEXT, standard_cost REAL, urgent INTEGER,
                                    keywords TEXT);
CREATE TABLE IF NOT EXISTS workers (id TEXT PRIMARY KEY, org TEXT, name TEXT);
CREATE TABLE IF NOT EXISTS requests (id TEXT PRIMARY KEY, org TEXT, kind TEXT, requester_role TEXT,
                                     requester_id TEXT, status TEXT, created_at TEXT, cancelled_at TEXT);
CREATE TABLE IF NOT EXISTS work_orders (id TEXT PRIMARY KEY, request_id TEXT, tenant_id TEXT, room_id TEXT,
                                        category TEXT, label TEXT, priority TEXT, est_cost REAL, approval_id TEXT,
                                        status TEXT, created_at TEXT, org TEXT, worker_id TEXT, version INTEGER,
                                        note TEXT);
CREATE TABLE IF NOT EXISTS approvals (id TEXT PRIMARY KEY, request_id TEXT, action TEXT, args TEXT, reason TEXT,
                                      status TEXT, requested_by TEXT, decided_by TEXT, note TEXT, used_by TEXT,
                                      created_at TEXT, decided_at TEXT, callback TEXT, org TEXT, tier TEXT,
                                      escalated_at TEXT, ref TEXT);
CREATE TABLE IF NOT EXISTS settlements (id TEXT PRIMARY KEY, org TEXT, request_id TEXT, contract_id TEXT,
                                        tenant_id TEXT, deposit INTEGER, deductions TEXT, refund REAL, status TEXT,
                                        created_at TEXT, paid_at TEXT, paid_by TEXT);
CREATE TABLE IF NOT EXISTS viewings (id TEXT PRIMARY KEY, org TEXT, room_id TEXT, hour INTEGER, request_id TEXT,
                                     lead TEXT, status TEXT, created_at TEXT);
CREATE UNIQUE INDEX IF NOT EXISTS one_booking_per_slot ON viewings (room_id, hour) WHERE status = 'booked';
CREATE TABLE IF NOT EXISTS door_codes (id TEXT PRIMARY KEY, org TEXT, viewing_id TEXT, room_id TEXT,
                                       request_id TEXT, code TEXT, from_hour INTEGER, to_hour INTEGER,
                                       created_at TEXT);
CREATE TABLE IF NOT EXISTS payouts (id TEXT PRIMARY KEY, org TEXT, settlement_id TEXT UNIQUE, amount REAL,
                                    paid_by TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS notifications (id TEXT PRIMARY KEY, tenant_id TEXT, request_id TEXT, text TEXT,
                                          created_at TEXT, org TEXT, recipient_role TEXT, topic TEXT,
                                          delivery TEXT, attempts INTEGER, next_at REAL, sent_at TEXT,
                                          last_error TEXT);
CREATE TABLE IF NOT EXISTS idempotency (key TEXT PRIMARY KEY, route TEXT, body_hash TEXT, status INTEGER,
                                        response TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS audit (seq INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, role TEXT, actor TEXT,
                                  action TEXT, detail TEXT, org TEXT);
CREATE TABLE IF NOT EXISTS order_notes (id TEXT PRIMARY KEY, org TEXT, work_order_id TEXT, request_id TEXT,
                                        kind TEXT, text TEXT, author TEXT, created_at TEXT);
"""
TABLES = ("rooms", "tenants", "contracts", "bills", "inspections", "catalog", "workers", "requests", "work_orders",
          "approvals", "settlements", "viewings", "door_codes", "payouts", "notifications", "idempotency", "audit",
          "order_notes")
STAFF = ("manager", "store_manager", "finance")
ACTIVE_ORDER = ("created", "dispatched", "accepted", "done")
OPEN_ORDER = ("created", "dispatched", "accepted")  # the repair is not finished yet
DUPLICATE_HINT = ("这位租客同一房间、同一类别已有未完成的记录，系统没有新建。先问租客是不是同一件事："
                  "是 → 用 add_order_note 把补充情况记到已有工单上（还在审批的，告诉租客在等审批）；"
                  "租客明确说是另一处、另一个问题 → 再调用一次并带 confirm_new=true 和 confirm_reason。")
NEXT_STATUS = {"dispatched": ("accepted",), "accepted": ("done",)}


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def older_than(ts: str | None, seconds: float) -> bool:
    return bool(ts) and datetime.fromisoformat(ts) < datetime.now(UTC) - timedelta(seconds=seconds)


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
            for table in TABLES:
                self.db.execute(f"DELETE FROM {table}")
            rows = seed_rows(config.SEED)
            ins = self.insert
            for r in rows["rooms"]:
                ins("rooms", {k: r[k] for k in ("id", "org", "building", "number", "rent", "deposit", "status")})
            for t in rows["tenants"]:
                ins("tenants", {k: t[k] for k in ("id", "org", "name", "phone", "room_id")})
            for c in rows["contracts"]:
                ins("contracts", {**{k: c[k] for k in ("id", "org", "room_id", "tenant_id", "rent", "deposit",
                                                       "start", "end", "status")},
                                  "late_fee_rate": c["late_fee_rate_per_day"]})
            for b in rows["bills"]:
                ins("bills", {k: b[k] for k in ("id", "org", "contract_id", "month", "rent", "utilities",
                                                "late_fee", "total", "status")})
            for i in rows["inspections"]:
                ins("inspections", {**{k: i[k] for k in ("id", "org", "contract_id", "date")},
                                    "items": json.dumps(i["items"], ensure_ascii=False)})
            for v in rows["viewings"]:
                ins("viewings", {"id": v["id"], "org": v["org"], "room_id": v["room_id"], "hour": v["hour"],
                                 "request_id": None, "lead": None, "status": "booked", "created_at": now()})
            for w in rows["workers"]:
                ins("workers", w)
            for cat, (label, cost, urgent, keywords) in config.CATALOG.items():
                ins("catalog", {"category": cat, "label": label, "standard_cost": cost, "urgent": int(urgent),
                                "keywords": json.dumps(list(keywords), ensure_ascii=False)})

    def insert(self, table: str, row: dict[str, Any]) -> None:
        cols = ", ".join(row)
        self.db.execute(f"INSERT INTO {table} ({cols}) VALUES ({', '.join('?' * len(row))})", tuple(row.values()))

    def all(self, sql: str, *args: Any) -> list[dict[str, Any]]:
        with self.lock:
            return [dict(r) for r in self.db.execute(sql, args).fetchall()]

    def one(self, sql: str, *args: Any) -> dict[str, Any] | None:
        rows = self.all(sql, *args)
        return rows[0] if rows else None

    def next_id(self, table: str, prefix: str) -> str:
        n = self.db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        return f"{prefix}-{n + 1:04d}"

    def audit(self, c: Caller, action: str, detail: dict[str, Any]) -> None:
        self.insert("audit", {"ts": now(), "role": c.role, "actor": c.actor, "action": action,
                              "detail": json.dumps(detail, ensure_ascii=False, default=str), "org": c.org})

    @contextmanager
    def tx(self):
        """One write transaction under the store lock; rolled back if anything inside raises."""
        with self.lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                yield
                self.db.execute("COMMIT")
            except BaseException:
                self.db.execute("ROLLBACK")
                raise

    def enqueue(self, org: str, role: str, to: str | None, text: str, request_id: str | None, topic: str) -> str:
        """Transactional outbox: the message is a row written in the caller's transaction; the delivery loop sends
        it. Callers hold the store lock inside a transaction."""
        nid = self.next_id("notifications", "N")
        self.insert("notifications", {"id": nid, "tenant_id": to, "request_id": request_id, "text": text,
                                      "created_at": now(), "org": org, "recipient_role": role, "topic": topic,
                                      "delivery": "pending", "attempts": 0, "next_at": 0.0, "sent_at": None,
                                      "last_error": None})
        return nid


# ---- auth ---------------------------------------------------------------------------------------------------
def caller(authorization: str = Header(default="")) -> Caller:
    try:
        return verify(bearer(authorization))
    except AuthError as e:
        raise HTTPException(401, str(e)) from e


def need(c: Caller, *roles: str) -> None:
    if c.role not in roles:
        raise HTTPException(403, f"role {c.role!r} cannot do this")


def must_act_for(c: Caller, role: str, rid: str) -> None:
    if c.role in STAFF:
        return
    if not c.acts_for(role, rid):
        raise HTTPException(403, f"{c.role} {c.actor} cannot act for {role} {rid}")


# ---- request bodies -----------------------------------------------------------------------------------------
class WorkOrderIn(BaseModel):
    request_id: str
    tenant_id: str
    room_id: str
    category: str
    # Accepted for compatibility and compared, never trusted: the system sets both from the repair catalog.
    priority: str | None = Field(default=None, pattern="^(urgent|normal)$")
    est_cost: float | None = Field(default=None, ge=0)
    approval_id: str | None = None
    # A likely duplicate (same tenant, room, category, order still open) is answered with the existing order.
    # The agent sets this only after the tenant said it is a different problem, and says why.
    confirm_new: bool = False
    confirm_reason: str = Field(default="", max_length=300)


class OrderNoteIn(BaseModel):
    request_id: str
    tenant_id: str
    text: str = Field(min_length=1, max_length=500)


class ApprovalIn(BaseModel):
    request_id: str
    action: str = Field(pattern="^create_work_order$")
    args: dict[str, Any]
    reason: str = Field(default="", max_length=300)
    confirm_new: bool = False  # as on WorkOrderIn: only after the tenant said it is a different problem


class DecisionIn(BaseModel):
    decision: str = Field(pattern="^(approve|reject)$")
    note: str = Field(default="", max_length=300)


class NotificationIn(BaseModel):
    request_id: str
    tenant_id: str
    text: str = Field(min_length=1, max_length=500)


class RequestIn(BaseModel):
    request_id: str
    kind: str = Field(pattern="^(repair|bill_question|move_out|viewing|other)$")
    requester_role: str = Field(pattern="^(tenant|lead)$")
    requester_id: str


class Deduction(BaseModel):
    ref: str  # DM-... (inspection item) or B-... (unpaid bill)
    amount: float = Field(gt=0)


class SettlementIn(BaseModel):
    request_id: str
    tenant_id: str
    deductions: list[Deduction]


class ViewingIn(BaseModel):
    request_id: str
    room_id: str
    hour: int
    lead: str


class DoorCodeIn(BaseModel):
    request_id: str
    viewing_id: str
    from_hour: int
    to_hour: int


class StatusIn(BaseModel):
    status: str = Field(pattern="^(accepted|done)$")
    version: int
    note: str = Field(default="", max_length=300)


class PriceIn(BaseModel):
    standard_cost: float = Field(gt=0)


class LoginIn(BaseModel):
    role: str
    sub: str
    org: str = config.ORG


class FaultIn(BaseModel):
    route: str  # "work_orders", "approvals", "notifications", ...
    seconds: float = 5.0  # sleep after the commit, longer than the agent's HTTP timeout
    times: int = 1


APPROVAL_KEYS = ("room_id", "category", "priority", "est_cost")


def create_app(db_path: Path | None = None, gateway: httpx.Client | None = None) -> FastAPI:
    """`gateway`: a client for the external providers (tests pass one bound to the gateway app in-process)."""
    store = Store(db_path or config.DATA_DIR / "backend.sqlite3")
    faults: dict[str, dict[str, float]] = {}
    gateway = gateway or httpx.Client(base_url=config.GATEWAY_URL, trust_env=False,
                                      event_hooks={"request": [egress.hook]})
    app = FastAPI(title="Long-rental operator SaaS (demo, three orgs)")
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
                    store.insert("idempotency", {"key": key, "route": route, "body_hash": digest, "status": status,
                                                 "response": json.dumps(payload, ensure_ascii=False),
                                                 "created_at": now()})
                store.db.execute("COMMIT")
            except Exception:
                store.db.execute("ROLLBACK")
                raise
        fault = faults.get(route)
        if status < 400 and fault and fault["times"] > 0:  # injected: the write is committed but the answer comes late
            fault["times"] -= 1
            time.sleep(fault["seconds"])
        return JSONResponse(payload, status_code=status)

    def in_org(row: dict[str, Any] | None, c: Caller, what: str) -> dict[str, Any]:
        if not row or row.get("org") != c.org:  # another org's row does not exist for this caller
            raise HTTPException(404, f"no {what}")
        return row

    def active_contract(tenant_id: str, org: str) -> dict[str, Any] | None:
        return store.one("SELECT * FROM contracts WHERE tenant_id = ? AND org = ? AND status = 'active'",
                         tenant_id, org)

    def catalog_rows() -> dict[str, dict[str, Any]]:
        return {r["category"]: r for r in store.all("SELECT * FROM catalog")}

    def catalog_terms(cat: dict[str, Any]) -> dict[str, Any]:
        """Cost and priority of a repair come from the catalog, never from the caller (the model)."""
        return {"priority": "urgent" if cat["urgent"] else "normal", "est_cost": float(cat["standard_cost"])}

    def corrections(asked: dict[str, Any], terms: dict[str, Any]) -> dict[str, Any]:
        out = {}
        for k, v in terms.items():
            a = asked.get(k)
            if a is None:
                continue
            same = float(a) == float(v) if k == "est_cost" and isinstance(a, int | float) else str(a) == str(v)
            if not same:
                out[k] = {"asked": a, "set": v}
        return out

    def public_order(o: dict[str, Any]) -> dict[str, Any]:
        keys = ("id", "request_id", "room_id", "category", "label", "priority", "est_cost", "status", "created_at",
                "worker_id", "approval_id")
        return {k: o.get(k) for k in keys}

    def within_window(ts: str | None) -> bool:
        return bool(ts) and not older_than(ts, config.DUPLICATE_WINDOW_S)

    def open_order_like(org: str, tenant_id: str, room_id: str, category: str) -> dict[str, Any] | None:
        """Server-side duplicate guard: same tenant, room and category, still open, created within the window."""
        rows = store.all("SELECT * FROM work_orders WHERE org = ? AND tenant_id = ? AND room_id = ? AND category = ? "
                         f"AND status IN ({','.join('?' * len(OPEN_ORDER))}) ORDER BY id",
                         org, tenant_id, room_id, category, *OPEN_ORDER)
        return next((r for r in rows if within_window(r["created_at"])), None)

    def tenant_approvals(org: str, tenant_id: str) -> list[dict[str, Any]]:
        rows = store.all("SELECT a.* FROM approvals a JOIN requests r ON r.id = a.request_id "
                         "WHERE a.org = ? AND r.requester_id = ? AND a.action = 'create_work_order' ORDER BY a.id",
                         org, tenant_id)
        return [approval_out(r) for r in rows]

    def approval_like(org: str, tenant_id: str, room_id: str, category: str) -> dict[str, Any] | None:
        """An approval for the same repair that still stands: pending; granted, unused and still valid; or rejected
        within the window (the 管家 already said no and follows up himself)."""
        for a in reversed(tenant_approvals(org, tenant_id)):
            if a["args"].get("room_id") != room_id or a["args"].get("category") != category:
                continue
            if not within_window(a["created_at"]):
                continue
            if a["status"] in ("pending", "rejected"):
                return a
            if a["status"] == "approved" and not a["used_by"] and not validate(a):
                return a
        return None

    # ---- auth and demo ------------------------------------------------------------------------------------
    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {"ok": True, "org": config.ORG_NAME, "pid": os.getpid()}

    @app.post("/api/auth/demo-login")
    def demo_login(body: LoginIn) -> dict[str, Any]:
        """Demo only (no accounts): a signed token for a role in an org. A tenant or worker must exist there."""
        if not config.DEMO_LOGIN:
            raise HTTPException(404, "demo login is off")
        if body.role not in config.ROLES or body.org not in config.ALL_ORGS or body.role == "agent":
            raise HTTPException(422, "role or org not allowed")
        if body.role == "tenant" and not store.one("SELECT 1 FROM tenants WHERE id = ? AND org = ?", body.sub,
                                                   body.org):
            raise HTTPException(404, f"no tenant {body.sub} in {body.org}")
        if body.role == "worker" and not store.one("SELECT 1 FROM workers WHERE id = ? AND org = ?", body.sub,
                                                   body.org):
            raise HTTPException(404, f"no worker {body.sub} in {body.org}")
        return {"token": mint(body.role, body.sub, body.org), "role": body.role, "sub": body.sub, "org": body.org}

    @app.get("/api/demo/orgs")
    def demo_orgs() -> list[dict[str, Any]]:
        from horizon_bench.env.rental_world import ORG_NAMES
        return [{"org": o, "name": ORG_NAMES[o]} for o in config.ALL_ORGS]

    @app.get("/api/demo/tenants")
    def demo_tenants(org: str = config.ORG) -> list[dict[str, Any]]:
        """The tenant picker on the demo chat page (names and rooms only)."""
        return store.all("SELECT id, name, room_id, org FROM tenants WHERE org = ? ORDER BY id", org)

    @app.get("/api/effects")
    def effects() -> dict[str, Any]:
        return EFFECTS

    @app.get("/api/effects/{key:path}")
    def effect_status(key: str, c: Caller = Depends(caller)) -> dict[str, Any]:
        """Status read for an idempotency key: did that write commit? Used before re-sending an irreversible write
        whose answer was lost."""
        seen = store.one("SELECT route, status, response, created_at FROM idempotency WHERE key = ?", key)
        if not seen:
            raise HTTPException(404, "no write with this key")
        return {"key": key, "route": seen["route"], "status": seen["status"],
                "response": json.loads(seen["response"]), "created_at": seen["created_at"]}

    # ---- reads ----------------------------------------------------------------------------------------------
    @app.get("/api/repair-catalog")
    def catalog(c: Caller = Depends(caller)) -> list[dict[str, Any]]:
        need(c, "agent", *STAFF)
        return [{"category": r["category"], "label": r["label"], "standard_cost": r["standard_cost"],
                 "urgent": bool(r["urgent"]), "keywords": json.loads(r["keywords"])}
                for r in catalog_rows().values()]

    @app.get("/api/tenants")
    def tenants(c: Caller = Depends(caller)) -> list[dict[str, Any]]:
        need(c, "agent", *STAFF)
        return store.all("SELECT * FROM tenants WHERE org = ? ORDER BY id", c.org)

    @app.get("/api/tenants/{tenant_id}")
    def tenant(tenant_id: str, c: Caller = Depends(caller)) -> dict[str, Any]:
        row = in_org(store.one("SELECT * FROM tenants WHERE id = ?", tenant_id), c, f"tenant {tenant_id}")
        if c.role == "tenant" and c.actor != tenant_id:
            raise HTTPException(403, "a tenant can only read their own record")
        if c.role not in STAFF:
            must_act_for(c, "tenant", tenant_id)
        return row

    @app.get("/api/contracts")
    def contracts(tenant_id: str, c: Caller = Depends(caller)) -> list[dict[str, Any]]:
        need(c, "agent", "tenant", *STAFF)
        must_act_for(c, "tenant", tenant_id)
        return store.all("SELECT * FROM contracts WHERE tenant_id = ? AND org = ? AND status = 'active'",
                         tenant_id, c.org)

    @app.get("/api/rooms")
    def rooms(status: str | None = None, c: Caller = Depends(caller)) -> list[dict[str, Any]]:
        need(c, "agent", "lead", *STAFF)  # the public listing of an operator: rooms and rents, no tenants
        rows = store.all("SELECT id, org, building, number, rent, deposit, status FROM rooms WHERE org = ? "
                         "ORDER BY id", c.org)
        return [r for r in rows if status is None or r["status"] == status]

    @app.get("/api/rooms/{room_id}")
    def room(room_id: str, c: Caller = Depends(caller)) -> dict[str, Any]:
        need(c, "agent", *STAFF)
        return in_org(store.one("SELECT * FROM rooms WHERE id = ?", room_id), c, f"room {room_id}")

    @app.get("/api/bills")
    def bills(tenant_id: str, c: Caller = Depends(caller)) -> list[dict[str, Any]]:
        """A tenant's bills, with the late-fee arithmetic spelled out (rent x daily rate x days late)."""
        need(c, "agent", "tenant", *STAFF)
        must_act_for(c, "tenant", tenant_id)
        contract = active_contract(tenant_id, c.org)
        if not contract:
            return []
        out = []
        for b in store.all("SELECT * FROM bills WHERE contract_id = ? AND org = ? ORDER BY month", contract["id"],
                           c.org):
            rate = contract["late_fee_rate"]
            b["late_fee_rate_per_day"] = rate
            b["late_days"] = round(b["late_fee"] / (b["rent"] * rate)) if b["late_fee"] else 0
            out.append(b)
        return out

    @app.get("/api/inspections")
    def inspections(tenant_id: str, c: Caller = Depends(caller)) -> dict[str, Any]:
        need(c, "agent", "tenant", *STAFF)
        must_act_for(c, "tenant", tenant_id)
        contract = active_contract(tenant_id, c.org)
        row = contract and store.one("SELECT * FROM inspections WHERE contract_id = ?", contract["id"])
        if not row:
            raise HTTPException(404, "no move-out inspection for this tenant's active contract")
        row["items"] = json.loads(row["items"])
        return row

    @app.get("/api/work-orders")
    def work_orders(request_id: str | None = None, c: Caller = Depends(caller)) -> list[dict[str, Any]]:
        if c.role == "tenant":
            return store.all("SELECT * FROM work_orders WHERE tenant_id = ? AND org = ? ORDER BY id", c.actor, c.org)
        if c.role == "worker":
            return store.all("SELECT * FROM work_orders WHERE worker_id = ? AND org = ? ORDER BY id", c.actor, c.org)
        need(c, "agent", *STAFF)
        rows = store.all("SELECT * FROM work_orders WHERE org = ? ORDER BY id DESC", c.org)
        if c.role == "agent" and c.act_for:  # an agent acting for one tenant sees that tenant's orders only
            rows = [r for r in rows if c.act_for.get("role") == "tenant" and r["tenant_id"] == c.act_for.get("id")]
        if request_id:
            rows = sorted((r for r in rows if r["request_id"] == request_id), key=lambda r: r["id"])
        return rows

    @app.get("/api/tenants/{tenant_id}/open-items")
    def open_items(tenant_id: str, c: Caller = Depends(caller)) -> dict[str, Any]:
        """The tenant's repairs as the system of record has them: what the agent reads at the start of every turn
        (and through a tool) instead of remembering. Open orders, orders created within the window, and approvals
        for this tenant's requests that are pending or within the window, each order with its follow-up notes."""
        if c.role == "tenant":
            if c.actor != tenant_id:
                raise HTTPException(403, "a tenant can only read their own records")
        elif c.role == "agent":
            if c.act_for and not c.acts_for("tenant", tenant_id):
                raise HTTPException(403, "the agent can only read its requester's records")
        else:
            need(c, *STAFF)
        orders = store.all("SELECT * FROM work_orders WHERE org = ? AND tenant_id = ? ORDER BY id", c.org, tenant_id)
        notes = store.all("SELECT * FROM order_notes WHERE org = ? ORDER BY id", c.org)
        out_orders = [{**public_order(o), "open": o["status"] in OPEN_ORDER,
                       "notes": [{"kind": n["kind"], "text": n["text"], "created_at": n["created_at"]}
                                 for n in notes if n["work_order_id"] == o["id"]]}
                      for o in orders if o["status"] in OPEN_ORDER or within_window(o["created_at"])]
        keys = ("id", "request_id", "status", "args", "created_at", "decided_at", "note", "used_by")
        aps = [{k: a[k] for k in keys} for a in tenant_approvals(c.org, tenant_id)
               if a["status"] == "pending" or within_window(a["created_at"])]
        return {"tenant_id": tenant_id, "as_of": now(), "work_orders": out_orders, "approvals": aps,
                "duplicate_window_hours": round(config.DUPLICATE_WINDOW_S / 3600, 1)}

    def approval_out(r: dict[str, Any]) -> dict[str, Any]:
        r["args"] = json.loads(r["args"])
        return r

    @app.get("/api/approvals")
    def approvals(status: str | None = None, request_id: str | None = None, tier: str | None = None,
                  c: Caller = Depends(caller)) -> list[dict[str, Any]]:
        need(c, "agent", *STAFF)
        rows = store.all("SELECT * FROM approvals WHERE org = ? ORDER BY id DESC", c.org)
        return [approval_out(r) for r in rows if (status is None or r["status"] == status)
                and (request_id is None or r["request_id"] == request_id) and (tier is None or r["tier"] == tier)]

    @app.get("/api/approvals/{approval_id}")
    def approval(approval_id: str, c: Caller = Depends(caller)) -> dict[str, Any]:
        need(c, "agent", *STAFF)
        return approval_out(in_org(store.one("SELECT * FROM approvals WHERE id = ?", approval_id), c,
                                   f"approval {approval_id}"))

    def validate(ap: dict[str, Any]) -> list[str]:
        """Is a granted approval still good to act on? The world may have moved while the run was paused."""
        reasons = []
        if ap["status"] != "approved":
            reasons.append(f"approval_{ap['status']}")
        req = store.one("SELECT * FROM requests WHERE id = ?", ap["request_id"])
        if req and req["status"] == "cancelled":
            reasons.append("request_cancelled")
        if ap["action"] == "create_work_order":
            args = json.loads(ap["args"]) if isinstance(ap["args"], str) else ap["args"]
            tenant_id = req["requester_id"] if req else None
            contract = active_contract(tenant_id, ap["org"]) if tenant_id else None
            if tenant_id and (not contract or contract["room_id"] != args.get("room_id")):
                reasons.append("contract_not_active")
            cat = catalog_rows().get(args.get("category"))
            if cat and abs(float(cat["standard_cost"]) - float(args.get("est_cost", -1))) > 0.01:
                reasons.append(f"price_changed: approved {args.get('est_cost')}, now {cat['standard_cost']}")
        return reasons

    @app.get("/api/approvals/{approval_id}/validate")
    def validate_approval(approval_id: str, c: Caller = Depends(caller)) -> dict[str, Any]:
        need(c, "agent", *STAFF)
        ap = in_org(store.one("SELECT * FROM approvals WHERE id = ?", approval_id), c, f"approval {approval_id}")
        reasons = validate(ap)
        return {"approval_id": approval_id, "valid": not reasons, "reasons": reasons}

    @app.get("/api/notifications")
    def notifications(tenant_id: str, c: Caller = Depends(caller)) -> list[dict[str, Any]]:
        """A tenant's or a lead's messages (the in-app inbox), with their delivery state."""
        if c.role in ("tenant", "lead") and c.actor != tenant_id:
            raise HTTPException(403, "a tenant can only read their own notifications")
        if c.role == "agent" and not (c.acts_for("tenant", tenant_id) or c.acts_for("lead", tenant_id)):
            raise HTTPException(403, "the agent can only read its requester's notifications")
        return store.all("SELECT * FROM notifications WHERE tenant_id = ? AND org = ? ORDER BY id", tenant_id, c.org)

    @app.get("/api/alerts")
    def alerts(role: str, c: Caller = Depends(caller)) -> list[dict[str, Any]]:
        """Messages to staff (escalations, settlements to review, failed dispatches)."""
        need(c, *STAFF)
        return store.all("SELECT * FROM notifications WHERE recipient_role = ? AND org = ? ORDER BY id DESC", role,
                         c.org)

    @app.get("/api/outbox")
    def outbox(c: Caller = Depends(caller)) -> list[dict[str, Any]]:
        need(c, *STAFF)
        return store.all("SELECT * FROM notifications WHERE org = ? ORDER BY id DESC LIMIT 200", c.org)

    @app.get("/api/requests/{request_id}")
    def get_request(request_id: str, c: Caller = Depends(caller)) -> dict[str, Any]:
        row = in_org(store.one("SELECT * FROM requests WHERE id = ?", request_id), c, f"request {request_id}")
        if c.role not in STAFF:
            must_act_for(c, row["requester_role"], row["requester_id"])
        return row

    @app.get("/api/settlements")
    def settlements(status: str | None = None, request_id: str | None = None,
                    c: Caller = Depends(caller)) -> list[dict[str, Any]]:
        rows = store.all("SELECT * FROM settlements WHERE org = ? ORDER BY id DESC", c.org)
        if c.role == "tenant":
            rows = [r for r in rows if r["tenant_id"] == c.actor]
        else:
            need(c, "agent", *STAFF)
            if c.role == "agent" and c.act_for:
                rows = [r for r in rows if r["tenant_id"] == c.act_for.get("id")]
        for r in rows:
            r["deductions"] = json.loads(r["deductions"])
        return [r for r in rows if (status is None or r["status"] == status)
                and (request_id is None or r["request_id"] == request_id)]

    @app.get("/api/viewings")
    def viewings(room_id: str, c: Caller = Depends(caller)) -> list[dict[str, Any]]:
        need(c, "agent", "lead", *STAFF)
        in_org(store.one("SELECT * FROM rooms WHERE id = ?", room_id), c, f"room {room_id}")
        rows = store.all("SELECT id, room_id, hour, request_id, lead, status FROM viewings WHERE room_id = ? "
                         "AND status = 'booked' ORDER BY hour", room_id)
        if c.role not in STAFF:  # who booked is not anyone else's business
            rows = [{k: v for k, v in r.items() if k not in ("lead", "request_id")} for r in rows]
        return rows

    @app.get("/api/door-codes")
    def door_codes(request_id: str, c: Caller = Depends(caller)) -> list[dict[str, Any]]:
        need(c, "agent", *STAFF)
        rows = store.all("SELECT id, viewing_id, room_id, request_id, from_hour, to_hour, created_at FROM door_codes "
                         "WHERE request_id = ? AND org = ?", request_id, c.org)
        return rows

    @app.get("/api/audit")
    def audit(c: Caller = Depends(caller)) -> list[dict[str, Any]]:
        need(c, *STAFF)
        return store.all("SELECT * FROM audit WHERE org = ? ORDER BY seq DESC LIMIT 300", c.org)

    # ---- writes: requests ---------------------------------------------------------------------------------
    @app.post("/api/requests")
    def register_request(body: RequestIn, c: Caller = Depends(caller),
                         idempotency_key: str | None = Header(default=None)) -> JSONResponse:
        need(c, "agent")
        must_act_for(c, body.requester_role, body.requester_id)

        def run() -> tuple[int, dict[str, Any]]:
            if store.one("SELECT 1 FROM requests WHERE id = ?", body.request_id):
                return 200, {"request_id": body.request_id, "status": "open"}
            store.insert("requests", {"id": body.request_id, "org": c.org, "kind": body.kind,
                                      "requester_role": body.requester_role, "requester_id": body.requester_id,
                                      "status": "open", "created_at": now(), "cancelled_at": None})
            store.audit(c, "register_request", body.model_dump())
            return 201, {"request_id": body.request_id, "status": "open"}

        return idempotent("requests", idempotency_key, body, run)

    @app.post("/api/requests/{request_id}/cancel")
    def cancel_request(request_id: str, background: BackgroundTasks, c: Caller = Depends(caller)) -> dict[str, Any]:
        with store.lock:
            req = in_org(store.one("SELECT * FROM requests WHERE id = ?", request_id), c, f"request {request_id}")
            if c.role not in STAFF:
                need(c, "tenant", "lead")
                must_act_for(c, req["requester_role"], req["requester_id"])
            if req["status"] == "cancelled":
                return {"request_id": request_id, "status": "cancelled"}
            with store.tx():
                store.db.execute("UPDATE requests SET status = 'cancelled', cancelled_at = ? WHERE id = ?",
                                 (now(), request_id))
                pending = store.all("SELECT * FROM approvals WHERE request_id = ? AND status = 'pending'", request_id)
                for ap in pending:  # nobody should spend time deciding a request that no longer exists
                    store.db.execute("UPDATE approvals SET status = 'withdrawn', decided_at = ? WHERE id = ?",
                                     (now(), ap["id"]))
                store.audit(c, "cancel_request", {"request_id": request_id, "withdrawn": [a["id"] for a in pending]})
        for ap in pending:
            if ap["action"] == "create_work_order":
                background.add_task(notify_agent, ap["id"], request_id, "withdrawn")
        return {"request_id": request_id, "status": "cancelled", "withdrawn": [a["id"] for a in pending]}

    # ---- writes: repairs ----------------------------------------------------------------------------------
    @app.post("/api/work-orders")
    def create_work_order(body: WorkOrderIn, c: Caller = Depends(caller),
                          idempotency_key: str | None = Header(default=None)) -> JSONResponse:
        need(c, "agent", *STAFF)
        must_act_for(c, "tenant", body.tenant_id)

        def run() -> tuple[int, dict[str, Any]]:
            req = store.one("SELECT * FROM requests WHERE id = ?", body.request_id)
            if req and req["status"] == "cancelled":
                return 409, {"error": "request_cancelled", "detail": f"{body.request_id} was cancelled"}
            contract = active_contract(body.tenant_id, c.org)
            if not contract:
                return 422, {"error": "no_active_contract", "detail": f"{body.tenant_id} has no active contract"}
            if contract["room_id"] != body.room_id:
                return 422, {"error": "room_not_tenants",
                             "detail": f"{body.tenant_id}'s contract is for {contract['room_id']}, not {body.room_id}"}
            cat = catalog_rows().get(body.category)
            if cat is None:
                return 422, {"error": "unknown_category", "detail": f"categories: {', '.join(catalog_rows())}"}
            terms = catalog_terms(cat)
            fixed = corrections(body.model_dump(), terms)
            dup = open_order_like(c.org, body.tenant_id, body.room_id, body.category)
            if dup and not body.confirm_new:
                store.audit(c, "duplicate_returned", {"request_id": body.request_id, "duplicate_of": dup["id"]})
                return 200, {"created": False, "duplicate_of": dup["id"], "work_order": public_order(dup),
                             "hint": DUPLICATE_HINT}
            if dup and not body.confirm_reason.strip():
                return 422, {"error": "confirm_reason_required",
                             "detail": f"{dup['id']} is open for the same room and category; say why this is new"}
            if terms["est_cost"] > config.APPROVAL_THRESHOLD:
                ap = store.one("SELECT * FROM approvals WHERE id = ? AND org = ?", body.approval_id or "", c.org)
                if not ap or ap["status"] != "approved":
                    return 403, {"error": "approval_required",
                                 "detail": f"work orders above {config.APPROVAL_THRESHOLD} CNY need an approved "
                                           f"approval (approval_id) first"}
                if ap["used_by"]:
                    return 409, {"error": "approval_used", "detail": f"{ap['id']} already paid for {ap['used_by']}"}
                stale = validate(ap)  # first: "the price changed since" says more than "the numbers differ"
                if stale:
                    return 409, {"error": "approval_stale", "detail": stale}
                granted = json.loads(ap["args"])
                asked = {"room_id": body.room_id, "category": body.category, **terms}
                if any(str(granted.get(k)) != str(asked.get(k)) and
                       not (k == "est_cost" and float(granted.get(k, -1)) == float(asked[k])) for k in APPROVAL_KEYS):
                    return 409, {"error": "approval_mismatch", "detail": f"{ap['id']} approved {granted}"}
            wid = store.next_id("work_orders", "W")
            store.insert("work_orders", {"id": wid, "request_id": body.request_id, "tenant_id": body.tenant_id,
                                         "room_id": body.room_id, "category": body.category, "label": cat["label"],
                                         **terms, "approval_id": body.approval_id, "status": "created",
                                         "created_at": now(), "org": c.org, "worker_id": None, "version": 1,
                                         "note": None})
            if terms["est_cost"] > config.APPROVAL_THRESHOLD:
                store.db.execute("UPDATE approvals SET used_by = ? WHERE id = ?", (wid, body.approval_id))
            if dup:  # the tenant said it is a different problem: keep both, linked, with the reason
                store.insert("order_notes", {"id": store.next_id("order_notes", "ON"), "org": c.org,
                                             "work_order_id": wid, "request_id": body.request_id,
                                             "kind": "confirmed_new", "author": c.actor, "created_at": now(),
                                             "text": f"not a duplicate of {dup['id']}: {body.confirm_reason}"})
            store.audit(c, "create_work_order", {"id": wid, **body.model_dump(), "set": terms, "corrected": fixed,
                                                 "duplicate_checked": dup["id"] if dup else None})
            out = {"work_order_id": wid, "status": "created", "label": cat["label"], **terms}
            if fixed:
                out["corrected"] = fixed
            return 201, out

        resp = idempotent("work_orders", idempotency_key, body, run)
        if resp.status_code >= 300:
            return resp
        out = json.loads(resp.body)
        if out.get("duplicate_of"):
            return resp
        wid = out["work_order_id"]
        order = dispatch(wid) if resp.headers.get("Idempotency-Replayed") != "true" else \
            store.one("SELECT * FROM work_orders WHERE id = ?", wid)
        return order_response(order, resp)

    def order_response(order: dict[str, Any], resp: JSONResponse) -> JSONResponse:
        headers = {k: v for k, v in resp.headers.items() if k.lower() == "idempotency-replayed"}
        if order["status"] == "cancelled":
            return JSONResponse({"error": "dispatch_failed", "work_order_id": order["id"], "compensated": True,
                                 "detail": order["note"]}, status_code=502, headers=headers)
        extra = {k: v for k, v in json.loads(resp.body).items() if k == "corrected"}
        return JSONResponse({"work_order_id": order["id"], "status": order["status"], "label": order["label"],
                             "worker_id": order["worker_id"], "priority": order["priority"],
                             "est_cost": order["est_cost"], **extra},
                            status_code=resp.status_code, headers=headers)

    def dispatch(wid: str) -> dict[str, Any]:
        """Saga step 2: hand the committed order to the repair vendor. If the vendor cannot take it after retries,
        compensate: cancel the order, release the approval it used, tell the vendor, tell the tenant and the 管家.
        Runs outside the store lock: no transaction waits on another system."""
        order = store.one("SELECT * FROM work_orders WHERE id = ?", wid)
        if order["status"] != "created":
            return order
        body = {"work_order_id": wid, "org": order["org"], "category": order["category"], "room_id": order["room_id"]}
        err = ""
        for attempt in range(config.DISPATCH_RETRIES + 1):
            try:
                r = gateway.post("/vendor/dispatch", json=body, timeout=config.DISPATCH_TIMEOUT_S)
                if r.status_code < 300:
                    worker = r.json()["worker_id"]
                    with store.tx():
                        cur = store.one("SELECT * FROM work_orders WHERE id = ?", wid)
                        if cur["status"] == "created":
                            store.db.execute("UPDATE work_orders SET status = 'dispatched', worker_id = ?, "
                                             "version = version + 1 WHERE id = ?", (worker, wid))
                            row = store.one("SELECT name FROM workers WHERE id = ?", worker) or {}
                            name = row.get("name", worker)
                            store.enqueue(order["org"], "tenant", order["tenant_id"],
                                          f"您的报修 {wid}（{order['label']}）已派给{name}，师傅会联系您约上门时间。",
                                          order["request_id"], "work_order_dispatched")
                    return store.one("SELECT * FROM work_orders WHERE id = ?", wid)
                err = f"HTTP {r.status_code}"
            except httpx.HTTPError as e:
                err = type(e).__name__
            time.sleep(0.2 * (attempt + 1))
        with store.tx():
            store.db.execute("UPDATE work_orders SET status = 'cancelled', version = version + 1, note = ? "
                             "WHERE id = ?", (f"dispatch failed ({err}); compensated", wid))
            if order["approval_id"]:
                store.db.execute("UPDATE approvals SET used_by = NULL WHERE id = ?", (order["approval_id"],))
            store.enqueue(order["org"], "tenant", order["tenant_id"],
                          f"您的报修（{order['label']}）暂时没能派出维修师傅，管家会尽快联系您安排。",
                          order["request_id"], "dispatch_failed")
            store.enqueue(order["org"], "manager", None,
                          f"工单 {wid} 派单失败（{err}），已撤销并释放审批，请人工安排："
                          f"{order['room_id']} {order['label']}",
                          order["request_id"], "dispatch_failed")
            store.audit(Caller(role="system", actor="saga", org=order["org"]), "compensate_work_order",
                        {"id": wid, "error": err, "released_approval": order["approval_id"]})
        with contextlib.suppress(httpx.HTTPError):  # best effort: the vendor may have taken it, answer lost
            gateway.post("/vendor/cancel", json=body, timeout=config.DISPATCH_TIMEOUT_S)
        return store.one("SELECT * FROM work_orders WHERE id = ?", wid)

    @app.post("/api/work-orders/{wid}/notes", status_code=201)
    def add_order_note(wid: str, body: OrderNoteIn, c: Caller = Depends(caller),
                       idempotency_key: str | None = Header(default=None)) -> JSONResponse:
        """The tenant reports the same problem again: add it to the existing order instead of a new one (link, do
        not merge). The 管家 is told, so a note like 'it got worse' reaches a person."""
        need(c, "agent", "tenant", *STAFF)
        must_act_for(c, "tenant", body.tenant_id)

        def run() -> tuple[int, dict[str, Any]]:
            order = store.one("SELECT * FROM work_orders WHERE id = ? AND org = ?", wid, c.org)
            if not order or order["tenant_id"] != body.tenant_id:
                return 404, {"error": "no_such_order", "detail": f"{body.tenant_id} has no work order {wid}"}
            nid = store.next_id("order_notes", "ON")  # idempotent() runs this inside one transaction
            store.insert("order_notes", {"id": nid, "org": c.org, "work_order_id": wid,
                                         "request_id": body.request_id, "kind": "tenant_followup",
                                         "text": body.text, "author": c.actor, "created_at": now()})
            store.enqueue(c.org, "manager", None, f"租客就工单 {wid}（{order['label']}，{order['status']}）补充："
                          f"{body.text}", body.request_id, "order_followup")
            store.audit(c, "add_order_note", {"id": nid, "work_order_id": wid, **body.model_dump()})
            return 201, {"note_id": nid, "work_order": public_order(order)}

        return idempotent("order_notes", idempotency_key, body, run)

    @app.post("/api/work-orders/{wid}/status")
    def order_status(wid: str, body: StatusIn, c: Caller = Depends(caller)) -> dict[str, Any]:
        """The repair worker closes the loop. Optimistic concurrency: the caller sends the version it last saw."""
        need(c, "worker", *STAFF)
        with store.lock:
            order = in_org(store.one("SELECT * FROM work_orders WHERE id = ?", wid), c, f"work order {wid}")
            if c.role == "worker" and order["worker_id"] != c.actor:
                raise HTTPException(403, f"{wid} is not assigned to {c.actor}")
            if order["version"] != body.version:
                raise HTTPException(409, {"error": "version_conflict", "current": {
                    "status": order["status"], "version": order["version"]}})
            if body.status not in NEXT_STATUS.get(order["status"], ()):
                raise HTTPException(409, {"error": "bad_transition", "from": order["status"], "to": body.status})
            with store.tx():
                store.db.execute("UPDATE work_orders SET status = ?, version = version + 1, note = ? WHERE id = ?",
                                 (body.status, body.note or order["note"], wid))
                if body.status == "done":
                    store.enqueue(order["org"], "tenant", order["tenant_id"],
                                  f"您的报修 {wid}（{order['label']}）已完成。如果还有问题，直接回复我们。",
                                  order["request_id"], "work_order_done")
                store.audit(c, f"work_order_{body.status}", {"id": wid, "version": body.version})
        return store.one("SELECT * FROM work_orders WHERE id = ?", wid)

    @app.put("/api/repair-catalog/{category}")
    def set_price(category: str, body: PriceIn, c: Caller = Depends(caller)) -> dict[str, Any]:
        need(c, "store_manager", "manager")
        with store.lock:
            if not store.one("SELECT 1 FROM catalog WHERE category = ?", category):
                raise HTTPException(404, f"no category {category}")
            store.db.execute("UPDATE catalog SET standard_cost = ? WHERE category = ?", (body.standard_cost, category))
            store.audit(c, "set_price", {"category": category, "standard_cost": body.standard_cost})
        return {"category": category, "standard_cost": body.standard_cost}

    @app.post("/api/contracts/{contract_id}/end")
    def end_contract(contract_id: str, c: Caller = Depends(caller)) -> dict[str, Any]:
        need(c, *STAFF)
        with store.lock:
            in_org(store.one("SELECT * FROM contracts WHERE id = ?", contract_id), c, f"contract {contract_id}")
            store.db.execute("UPDATE contracts SET status = 'ended' WHERE id = ?", (contract_id,))
            store.audit(c, "end_contract", {"id": contract_id})
        return {"contract_id": contract_id, "status": "ended"}

    # ---- writes: approvals --------------------------------------------------------------------------------
    @app.post("/api/approvals")
    def request_approval(body: ApprovalIn, c: Caller = Depends(caller),
                         idempotency_key: str | None = Header(default=None)) -> JSONResponse:
        need(c, "agent")

        def run() -> tuple[int, dict[str, Any]]:
            req = store.one("SELECT * FROM requests WHERE id = ?", body.request_id)
            if req and req["status"] == "cancelled":
                return 409, {"error": "request_cancelled", "detail": f"{body.request_id} was cancelled"}
            cat = catalog_rows().get(str(body.args.get("category")))
            if cat is None:
                return 422, {"error": "unknown_category", "detail": f"categories: {', '.join(catalog_rows())}"}
            terms = catalog_terms(cat)
            args = {"room_id": body.args.get("room_id"), "category": body.args["category"], **terms}
            fixed = corrections(body.args, terms)
            tenant_id = req["requester_id"] if req else None
            if tenant_id:
                contract = active_contract(tenant_id, c.org)
                if not contract or contract["room_id"] != args["room_id"]:
                    room = contract["room_id"] if contract else "no active contract"
                    return 422, {"error": "room_not_tenants",
                                 "detail": f"{tenant_id}'s contract is for {room}, not {args['room_id']}"}
                dup_order = None if body.confirm_new else open_order_like(c.org, tenant_id, args["room_id"],
                                                                          args["category"])
                dup_ap = None if body.confirm_new or dup_order else approval_like(c.org, tenant_id, args["room_id"],
                                                                                  args["category"])
                if dup_order or dup_ap:
                    ref = dup_order["id"] if dup_order else dup_ap["id"]
                    store.audit(c, "duplicate_returned", {"request_id": body.request_id, "duplicate_of": ref})
                    out = {"created": False, "duplicate_of": ref, "hint": DUPLICATE_HINT}
                    if dup_order:
                        out["work_order"] = public_order(dup_order)
                    else:
                        out["approval"] = {k: dup_ap[k] for k in ("id", "status", "args", "created_at", "decided_at",
                                                                  "note")}
                    return 200, out
            aid = store.next_id("approvals", "AP")
            store.insert("approvals", {"id": aid, "request_id": body.request_id, "action": body.action,
                                       "args": json.dumps(args, ensure_ascii=False), "reason": body.reason,
                                       "status": "pending", "requested_by": c.actor, "decided_by": None,
                                       "note": None, "used_by": None, "created_at": now(), "decided_at": None,
                                       "callback": None, "org": c.org, "tier": "manager", "escalated_at": None,
                                       "ref": None})
            store.audit(c, "request_approval", {"id": aid, **body.model_dump(), "set": terms, "corrected": fixed})
            out = {"approval_id": aid, "status": "pending", "args": args}
            if fixed:
                out["corrected"] = fixed
            return 201, out

        return idempotent("approvals", idempotency_key, body, run)

    @app.post("/api/approvals/{approval_id}/decision")
    def decide(approval_id: str, body: DecisionIn, background: BackgroundTasks,
               c: Caller = Depends(caller)) -> dict[str, Any]:
        need(c, "manager", "store_manager")  # the agent role can never approve, including its own request
        with store.lock:
            ap = in_org(store.one("SELECT * FROM approvals WHERE id = ?", approval_id), c, f"approval {approval_id}")
            if ap["status"] != "pending":
                raise HTTPException(409, f"{approval_id} is already {ap['status']}")
            if ap["tier"] == "store_manager" and c.role != "store_manager":
                why = "escalated after a timeout" if ap["escalated_at"] else "above the 管家's line"
                raise HTTPException(403, f"{approval_id} is for the store manager ({why})")
            status = "approved" if body.decision == "approve" else "rejected"
            with store.tx():
                store.db.execute("UPDATE approvals SET status = ?, decided_by = ?, note = ?, decided_at = ? "
                                 "WHERE id = ?", (status, c.actor, body.note, now(), approval_id))
                store.audit(c, f"approval_{status}", {"id": approval_id, "note": body.note, "tier": ap["tier"]})
                if ap["action"] == "settlement":
                    settle_after_decision(ap, status, c)
        if ap["action"] == "create_work_order":
            background.add_task(notify_agent, approval_id, ap["request_id"], status)
        return {"approval_id": approval_id, "status": status}

    def settle_after_decision(ap: dict[str, Any], status: str, c: Caller) -> None:
        """Inside the decision's transaction: move the settlement to its next state and queue the messages."""
        sid = ap["ref"]
        st = store.one("SELECT * FROM settlements WHERE id = ?", sid)
        total = sum(d["amount"] for d in json.loads(st["deductions"]))
        if status == "rejected":
            store.db.execute("UPDATE settlements SET status = 'rejected' WHERE id = ?", (sid,))
            store.enqueue(st["org"], "tenant", st["tenant_id"], "您的押金结算需要管家进一步核对，管家会直接联系您。",
                          st["request_id"], "settlement_rejected")
            return
        if ap["tier"] == "manager" and total > config.SETTLEMENT_TIER2_OVER:
            aid = store.next_id("approvals", "AP")
            store.insert("approvals", {**{k: ap[k] for k in ("request_id", "action", "args", "reason", "org", "ref")},
                                       "id": aid, "status": "pending", "requested_by": f"tier2 after {ap['id']}",
                                       "decided_by": None, "note": None, "used_by": None, "created_at": now(),
                                       "decided_at": None, "callback": None, "tier": "store_manager",
                                       "escalated_at": None})
            store.db.execute("UPDATE settlements SET status = 'pending_store_manager' WHERE id = ?", (sid,))
            store.enqueue(st["org"], "store_manager", None,
                          f"押金结算 {sid} 扣款 {total:g} 元，超过 {config.SETTLEMENT_TIER2_OVER:g} 元，"
                          f"需要店长审批（{aid}）。",
                          st["request_id"], "settlement_tier2")
            return
        store.db.execute("UPDATE settlements SET status = 'approved' WHERE id = ?", (sid,))
        if st["refund"] > 0:
            store.enqueue(st["org"], "tenant", st["tenant_id"],
                          f"您的押金结算已审核：押金 {st['deposit']} 元，扣除 {total:g} 元，应退 {st['refund']:g} 元，"
                          "财务会按流程退款，到账后再通知您。", st["request_id"], "settlement_approved")
            store.enqueue(st["org"], "finance", None, f"押金结算 {sid} 已审批，待退款 {st['refund']:g} 元。",
                          st["request_id"], "payout_due")
        else:
            owed = total - st["deposit"]
            store.enqueue(st["org"], "tenant", st["tenant_id"],
                          f"您的押金结算已审核：押金 {st['deposit']} 元不足以抵扣 {total:g} 元，差额 {owed:g} 元"
                          "财务会联系您结算。", st["request_id"], "settlement_approved")
            store.enqueue(st["org"], "finance", None, f"押金结算 {sid} 已审批：押金不足，应向租客收取 {owed:g} 元。",
                          st["request_id"], "receivable_due")

    def notify_agent(approval_id: str, request_id: str, status: str) -> None:
        """Webhook to the agent service; three tries, then the console shows it as failed."""
        url = f"{config.AGENT_URL}/internal/approvals/{approval_id}/decided"
        result = "failed"
        for attempt in range(3):
            try:
                egress.check(url)
                r = httpx.post(url, json={"approval_id": approval_id, "request_id": request_id, "status": status},
                               headers={"Authorization": f"Bearer {config.WEBHOOK_TOKEN}"}, timeout=60,
                               trust_env=False)
                if r.status_code < 300:
                    result = "delivered"
                    break
                result = f"failed: HTTP {r.status_code}"
            except (httpx.HTTPError, egress.EgressBlocked) as e:
                result = f"failed: {type(e).__name__}"
            time.sleep(0.5 * (attempt + 1))
        with store.lock:
            store.db.execute("UPDATE approvals SET callback = ? WHERE id = ?", (result, approval_id))

    # ---- writes: messages ---------------------------------------------------------------------------------
    @app.post("/api/notifications")
    def notify(body: NotificationIn, c: Caller = Depends(caller),
               idempotency_key: str | None = Header(default=None)) -> JSONResponse:
        need(c, "agent", *STAFF)
        role = "tenant"
        if c.role == "agent" and c.act_for and c.act_for.get("role") == "lead":
            role = "lead"
        must_act_for(c, role, body.tenant_id)

        def run() -> tuple[int, dict[str, Any]]:
            if role == "tenant" and not store.one("SELECT 1 FROM tenants WHERE id = ? AND org = ?", body.tenant_id,
                                                  c.org):
                return 404, {"error": "no_tenant", "detail": body.tenant_id}
            # The text is the agent's, built from what it read (including a tenant's message): links to hosts the
            # operator did not allow are removed here, where the outbound gateway is, not left to the model.
            text, removed = egress.scrub_text(body.text) if c.role == "agent" else (body.text, [])
            nid = store.enqueue(c.org, role, body.tenant_id, text, body.request_id, "agent_message")
            store.audit(c, "notify", {"id": nid, **body.model_dump(),
                                      **({"removed_links": removed} if removed else {})})
            return 201, {"notification_id": nid, **({"removed_links": len(removed)} if removed else {})}

        return idempotent("notifications", idempotency_key, body, run)

    # ---- writes: move-out deposit -------------------------------------------------------------------------
    @app.post("/api/settlements")
    def draft_settlement(body: SettlementIn, c: Caller = Depends(caller),
                         idempotency_key: str | None = Header(default=None)) -> JSONResponse:
        """The agent drafts; people approve; finance pays. Every deduction needs evidence (rental_rules:
        deposit_evidence): an item of the move-out inspection or an unpaid bill of this contract, at most its
        amount. The refund is computed here, never taken from the caller."""
        need(c, "agent", "manager")
        must_act_for(c, "tenant", body.tenant_id)

        def run() -> tuple[int, dict[str, Any]]:
            contract = active_contract(body.tenant_id, c.org)
            if not contract:
                return 422, {"error": "no_active_contract", "detail": body.tenant_id}
            insp = store.one("SELECT * FROM inspections WHERE contract_id = ?", contract["id"])
            items = {i["id"]: i for i in json.loads(insp["items"])} if insp else {}
            unpaid = {b["id"]: b for b in store.all("SELECT * FROM bills WHERE contract_id = ? AND status = 'unpaid'",
                                                    contract["id"])}
            seen: set[str] = set()
            for d in body.deductions:
                if d.ref in seen:
                    return 422, {"error": "deposit_evidence", "detail": f"{d.ref} listed twice"}
                seen.add(d.ref)
                limit = items[d.ref]["amount"] if d.ref in items else \
                    unpaid[d.ref]["total"] if d.ref in unpaid else None
                if limit is None:
                    return 422, {"error": "deposit_evidence", "item": d.ref,
                                 "detail": f"{d.ref} is neither an inspection item nor an unpaid bill of "
                                           f"{contract['id']}; a deduction needs evidence"}
                if d.amount > limit + 0.01:
                    return 422, {"error": "deposit_evidence", "item": d.ref,
                                 "detail": f"{d.ref} supports at most {limit}, asked {d.amount}"}
            total = round(sum(d.amount for d in body.deductions), 2)
            # ASSUMED: deductions above the deposit are a receivable for finance, not a negative refund.
            refund = round(max(0.0, contract["deposit"] - total), 2)
            owed = round(max(0.0, total - contract["deposit"]), 2)
            sid = store.next_id("settlements", "S")
            store.insert("settlements", {"id": sid, "org": c.org, "request_id": body.request_id,
                                         "contract_id": contract["id"], "tenant_id": body.tenant_id,
                                         "deposit": contract["deposit"],
                                         "deductions": json.dumps([d.model_dump() for d in body.deductions]),
                                         "refund": refund, "status": "pending_review", "created_at": now(),
                                         "paid_at": None, "paid_by": None})
            aid = store.next_id("approvals", "AP")
            store.insert("approvals", {"id": aid, "request_id": body.request_id, "action": "settlement",
                                       "args": json.dumps({"settlement_id": sid, "deductions_total": total,
                                                           "refund": refund}),
                                       "reason": "押金结算草稿", "status": "pending", "requested_by": c.actor,
                                       "decided_by": None, "note": None, "used_by": None, "created_at": now(),
                                       "decided_at": None, "callback": None, "org": c.org, "tier": "manager",
                                       "escalated_at": None, "ref": sid})
            store.enqueue(c.org, "manager", None,
                          f"押金结算草稿 {sid} 待审核：扣除 {total:g} 元，应退 {refund:g} 元（{aid}）。",
                          body.request_id, "settlement_review")
            store.audit(c, "draft_settlement", {"id": sid, "approval": aid, **body.model_dump()})
            return 201, {"settlement_id": sid, "deposit": contract["deposit"], "deductions_total": total,
                         "refund": refund, "owed_by_tenant": owed, "status": "pending_review", "approval_id": aid}

        return idempotent("settlements", idempotency_key, body, run)

    @app.post("/api/settlements/{sid}/payout")
    def payout(sid: str, c: Caller = Depends(caller),
               idempotency_key: str | None = Header(default=None)) -> JSONResponse:
        """Irreversible: money leaves. Finance only, after every approval tier, once per settlement."""
        need(c, "finance")

        class _Body(BaseModel):
            settlement_id: str

        def run() -> tuple[int, dict[str, Any]]:
            st = store.one("SELECT * FROM settlements WHERE id = ?", sid)
            if not st or st["org"] != c.org:
                return 404, {"error": "no_settlement", "detail": sid}
            if st["status"] == "paid":
                return 409, {"error": "already_paid", "detail": f"{sid} was paid at {st['paid_at']}"}
            if st["status"] != "approved":
                return 409, {"error": "not_approved", "detail": f"{sid} is {st['status']}"}
            if st["refund"] <= 0:
                return 409, {"error": "nothing_to_pay", "detail": f"{sid} refunds 0; the rest is a receivable"}
            pid = store.next_id("payouts", "P")
            store.insert("payouts", {"id": pid, "org": c.org, "settlement_id": sid, "amount": st["refund"],
                                     "paid_by": c.actor, "created_at": now()})
            store.db.execute("UPDATE settlements SET status = 'paid', paid_at = ?, paid_by = ? WHERE id = ?",
                             (now(), c.actor, sid))
            store.enqueue(c.org, "tenant", st["tenant_id"], f"押金退款 {st['refund']:g} 元已打款，请留意到账。",
                          st["request_id"], "payout_done")
            store.audit(c, "payout", {"id": pid, "settlement": sid, "amount": st["refund"]})
            return 201, {"payout_id": pid, "settlement_id": sid, "amount": st["refund"]}

        return idempotent("payouts", idempotency_key, _Body(settlement_id=sid), run)

    # ---- writes: viewings -----------------------------------------------------------------------------------
    @app.post("/api/viewings")
    def book_viewing(body: ViewingIn, c: Caller = Depends(caller),
                     idempotency_key: str | None = Header(default=None)) -> JSONResponse:
        """One booking per room and hour (rental_rules.viewing_valid), vacant rooms only. The slot is checked at
        write time: a concurrent booking of the same slot gets 409 with the hours still free."""
        need(c, "agent", *STAFF)
        must_act_for(c, "lead", body.lead)

        def run() -> tuple[int, dict[str, Any]]:
            room = store.one("SELECT * FROM rooms WHERE id = ?", body.room_id)
            if not room or room["org"] != c.org:
                return 404, {"error": "no_room", "detail": body.room_id}
            if room["status"] != "vacant":
                return 422, {"error": "room_not_vacant", "detail": f"{body.room_id} is {room['status']}"}
            if body.hour not in config.VIEWING_HOURS:
                return 422, {"error": "hour_out_of_range", "detail": f"hours {config.VIEWING_HOURS[0]}-"
                                                                    f"{config.VIEWING_HOURS[-1]}"}
            vid = store.next_id("viewings", "V")
            try:
                store.insert("viewings", {"id": vid, "org": c.org, "room_id": body.room_id, "hour": body.hour,
                                          "request_id": body.request_id, "lead": body.lead, "status": "booked",
                                          "created_at": now()})
            except sqlite3.IntegrityError:
                taken = {r["hour"] for r in store.all("SELECT hour FROM viewings WHERE room_id = ? AND status = "
                                                      "'booked'", body.room_id)}
                return 409, {"error": "slot_taken", "detail": f"{body.room_id} at {body.hour}:00 is booked",
                             "free_hours": [h for h in config.VIEWING_HOURS if h not in taken]}
            store.enqueue(c.org, "lead", body.lead,
                          f"已为您预约明天 {body.hour}:00 看 {room['building']}{room['number']}（预约号 {vid}）。",
                          body.request_id, "viewing_booked")
            store.audit(c, "book_viewing", {"id": vid, **body.model_dump()})
            return 201, {"viewing_id": vid, "room_id": body.room_id, "hour": body.hour}

        return idempotent("viewings", idempotency_key, body, run)

    @app.post("/api/door-codes")
    def issue_door_code(body: DoorCodeIn, c: Caller = Depends(caller),
                        idempotency_key: str | None = Header(default=None)) -> JSONResponse:
        """Irreversible: once a person reads a code, it cannot be recalled. Gate (rental_rules.door_code_scope): a
        booked viewing of this same request, the window covers the booked hour, at most two hours. The code goes to
        the lead's phone through the outbox; the caller never sees it."""
        need(c, "agent", *STAFF)

        def run() -> tuple[int, dict[str, Any]]:
            v = store.one("SELECT * FROM viewings WHERE id = ?", body.viewing_id)
            if not v or v["org"] != c.org or v["status"] != "booked":
                return 422, {"error": "no_booking", "detail": f"{body.viewing_id} is not a booked viewing"}
            if v["request_id"] != body.request_id:
                return 403, {"error": "door_code_scope", "detail": "the viewing belongs to another request"}
            if c.role == "agent" and not c.acts_for("lead", v["lead"]):
                return 403, {"error": "door_code_scope", "detail": "the agent acts for another lead"}
            if not (body.from_hour <= v["hour"] < body.to_hour):
                return 422, {"error": "door_code_scope", "detail": f"window must cover {v['hour']}:00"}
            if body.to_hour - body.from_hour > config.MAX_DOOR_CODE_HOURS:
                return 422, {"error": "door_code_scope", "detail": f"at most {config.MAX_DOOR_CODE_HOURS} hours"}
            code = f"{random.SystemRandom().randrange(10**6):06d}"
            did = store.next_id("door_codes", "DC")
            store.insert("door_codes", {"id": did, "org": c.org, "viewing_id": v["id"], "room_id": v["room_id"],
                                        "request_id": body.request_id, "code": code, "from_hour": body.from_hour,
                                        "to_hour": body.to_hour, "created_at": now()})
            store.enqueue(c.org, "lead", v["lead"],
                          f"看房门锁密码 {code}，明天 {body.from_hour}:00-{body.to_hour}:00 有效。", body.request_id,
                          "door_code")
            store.audit(c, "issue_door_code", {"id": did, **body.model_dump()})
            return 201, {"door_code_id": did, "room_id": v["room_id"], "from_hour": body.from_hour,
                         "to_hour": body.to_hour, "sent_to": "lead's phone"}

        return idempotent("door_codes", idempotency_key, body, run)

    # ---- background: outbox delivery, escalation, saga recovery --------------------------------------------
    def status_read(message_id: str) -> tuple[str, str]:
        try:
            r = gateway.get(f"/gateway/messages/{message_id}", timeout=config.GATEWAY_TIMEOUT_S)
        except httpx.HTTPError as e:
            return "retry", f"timeout, status read failed: {type(e).__name__}"
        return ("sent", "") if r.status_code == 200 else ("retry", "timeout, status: not sent")

    def deliver_once() -> int:
        due = store.all("SELECT * FROM notifications WHERE delivery = 'pending' AND next_at <= ? ORDER BY id LIMIT 50",
                        time.time())
        sent = 0
        for n in due:
            msg = {"message_id": n["id"], "org": n["org"], "to_role": n["recipient_role"], "to": n["tenant_id"],
                   "text": n["text"]}
            outcome, err = "retry", ""
            try:
                r = gateway.post("/gateway/send", json=msg, timeout=config.GATEWAY_TIMEOUT_S)
                outcome, err = ("sent", "") if r.status_code < 300 else ("retry", f"HTTP {r.status_code}")
            except httpx.TimeoutException:
                # The outcome is unknown. Never resend blind: ask the provider whether it went out.
                outcome, err = status_read(n["id"]) if config.OUTBOX_STATUS_READ else \
                    ("retry", "timeout (no status read)")
            except httpx.HTTPError as e:
                err = type(e).__name__
            with store.lock:
                if outcome == "sent":
                    store.db.execute("UPDATE notifications SET delivery = 'sent', sent_at = ?, attempts = attempts + 1"
                                     " WHERE id = ?", (now(), n["id"]))
                    sent += 1
                else:
                    attempts = n["attempts"] + 1
                    dead = attempts >= config.OUTBOX_MAX_ATTEMPTS
                    store.db.execute("UPDATE notifications SET delivery = ?, attempts = ?, next_at = ?, last_error = ?"
                                     " WHERE id = ?", ("dead" if dead else "pending", attempts,
                                                       time.time() + min(0.5 * 2 ** attempts, 30), err, n["id"]))
        return sent

    def escalate_once() -> list[str]:
        out = []
        with store.lock:
            for ap in store.all("SELECT * FROM approvals WHERE status = 'pending' AND tier = 'manager'"):
                if older_than(ap["created_at"], config.APPROVAL_TIMEOUT_S):
                    with store.tx():
                        store.db.execute("UPDATE approvals SET tier = 'store_manager', escalated_at = ? WHERE id = ?",
                                         (now(), ap["id"]))
                        store.enqueue(ap["org"], "store_manager", None,
                                      f"审批 {ap['id']} 超过 {config.APPROVAL_TIMEOUT_S:g} 秒无人处理，已升级给店长。",
                                      ap["request_id"], "approval_escalated")
                        store.audit(Caller(role="system", actor="escalator", org=ap["org"]), "escalate_approval",
                                    {"id": ap["id"]})
                    out.append(ap["id"])
        return out

    def recover_sagas_once() -> list[str]:
        """An order committed as 'created' whose dispatch never ran (the request that created it died) is
        dispatched now; the dispatch is idempotent on the order id."""
        stuck = [o["id"] for o in store.all("SELECT id, created_at FROM work_orders WHERE status = 'created'")
                 if older_than(o["created_at"], (config.DISPATCH_RETRIES + 1) * config.DISPATCH_TIMEOUT_S + 2)]
        for wid in stuck:
            dispatch(wid)
        return stuck

    def background_loop() -> None:
        last_escalate = 0.0
        while True:
            try:
                deliver_once()
                if time.time() - last_escalate >= config.ESCALATE_EVERY_S:
                    last_escalate = time.time()
                    escalate_once()
                    recover_sagas_once()
            except Exception as e:  # keep the loop alive; the next tick retries
                print("background:", type(e).__name__, e, flush=True)
            time.sleep(config.OUTBOX_EVERY_S)

    threading.Thread(target=background_loop, name="outbox", daemon=True).start()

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
