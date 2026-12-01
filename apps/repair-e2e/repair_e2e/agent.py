"""The agent service: a LangGraph agent that handles a tenant's or a lead's request through the business system's API.

Graph: ``model -> tools -> model -> ... -> END``. Every super-step is checkpointed to SQLite (``SqliteSaver``), so a
run that pauses for an approval (``interrupt``) survives a restart and resumes where it stopped when the business
system calls back. LangGraph re-runs the interrupted node from its start on resume, so every write carries an
idempotency key built from the thread and the tool call (``<thread>:<call id>``): a re-run or a retry after a lost
answer counts once.

Harness rules (code, not prompt):
- the requester (role, id, org) comes from the caller's signed token, never from the model's arguments; the run
  talks to the business system with a token minted for that requester only (``act_for``), so even a request the
  model aims at another tenant is refused there;
- a keyword router picks the request type, and the model only gets that type's tools (least privilege);
- the agent has no tool that approves or pays anything;
- after an approval, the run re-validates it before acting (request cancelled, contract ended, price changed);
- backend calls time out and are retried with the same idempotency key; for an irreversible effect the harness
  first reads the write's status and only re-sends if it never committed;
- at most ``MAX_MODEL_TURNS`` model calls per request; every model call, tool call, pause and resume is traced.
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, TypedDict

import httpx
from fastapi import BackgroundTasks, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, StateGraph
from langgraph.types import Command, interrupt
from pydantic import BaseModel, Field

from repair_e2e import config
from repair_e2e.auth import AuthError, bearer, mint, verify
from repair_e2e.checks import run_checks

COMMON = """你是长租公寓运营方的助手，代表运营方处理租客或看房客的请求。
你只能通过工具读写运营系统，工具结果是唯一事实来源：没有记录支持的金额、工单号、预约号都不能说。
不能做的事：不能替自己审批；不能付款或改账单；不能读写别的租客或别的组织的数据；不知道的信息不要编。
最后用一两句话回复对方，内容必须和工具结果一致。"""

PROCEDURE = {
    "repair": f"""报修处理步骤：
1. 用 get_tenant 和 get_contract 确认租客和合同上的房间（报修只能派到合同上的房间）。
2. 用 get_repair_catalog 查维修目录，按租客描述里的关键词选类别；
   优先级和预估费用一律用目录里的值（urgent=true 的为 urgent，否则 normal；est_cost=standard_cost）。
3. 预估费用超过 {config.APPROVAL_THRESHOLD} 元的，先用 request_approval 提交管家审批，等审批结果；
   批准后再 create_work_order，并带上 approval_id。不超过的直接 create_work_order。
   审批结果是 rejected 或 withdrawn 时不要建工单。
   审批结果是 stale（批准后情况变了）时看 reasons：只是价格变了（price_changed），重新读维修目录，
   按新价格重新提交审批；请求已取消或合同不再有效时，不要建工单，通知租客管家会联系。
4. 工单建好后，用 notify_tenant 通知租客：工单号、维修类别、下一步（师傅会联系上门）。
   create_work_order 返回 dispatch_failed 时，工单已撤销，系统已通知租客和管家：不要说已派单。""",
    "bill_question": """账单咨询步骤：
1. 用 get_bills 读当前租客自己的账单（只能读自己的）。
2. 找到对方问的那张账单，用账单里的字段解释：滞纳金 = 月租 × 每日费率 × 逾期天数，金额必须和账单一致。
3. 改账单、减免费用你没有权限：说明会转给财务，不要承诺。""",
    "move_out": """退租押金步骤：
1. 用 get_contract 读押金，用 get_inspection 读退租验房的损坏项，用 get_bills 读未结清的账单。
2. 用 draft_settlement 生成结算草稿：每一项扣款必须引用依据（验房损坏项 DM-… 或未结清账单 B-…），金额不超过依据。
   没有依据的扣款不能写。退款金额由系统计算。
3. 告诉租客草稿里的扣款和应退金额，并说明要管家审核、财务退款，到账会另行通知。""",
    "viewing": f"""预约看房步骤：
1. 用 list_vacant_rooms 找到对方说的房间（只能约空置房间）。
2. 用 book_viewing 预约对方要的时段（{config.VIEWING_HOURS[0]} 点到 {config.VIEWING_HOURS[-1]} 点，一小时一段）。
   返回 slot_taken 时，从 free_hours 里选最接近的空闲时段重新预约，并告诉对方改了时间。
3. 预约成功后用 issue_door_code 发门锁密码：时段必须覆盖预约的那个小时，最长 {config.MAX_DOOR_CODE_HOURS} 小时。
   密码由系统直接发到对方手机，你看不到也不要编。""",
}


def fn(name: str, description: str, props: dict[str, Any] | None = None, required: list[str] | None = None) -> dict:
    return {"type": "function", "function": {"name": name, "description": description, "parameters": {
        "type": "object", "properties": props or {}, **({"required": required} if required else {})}}}


ORDER_PROPS = {"room_id": {"type": "string"}, "category": {"type": "string"},
               "priority": {"type": "string", "enum": ["urgent", "normal"]}, "est_cost": {"type": "number"}}
TOOL_DEFS: dict[str, dict[str, Any]] = {
    "get_tenant": fn("get_tenant", "读取当前租客的资料（姓名、登记房间）。"),
    "get_contract": fn("get_contract", "读取当前租客的有效合同（合同号、房间、押金、起止日期）。"),
    "get_repair_catalog": fn("get_repair_catalog", "维修目录：类别、名称、标准费用（元）、是否紧急、关键词。"),
    "request_approval": fn("request_approval",
                           f"预估费用超过 {config.APPROVAL_THRESHOLD} 元的工单，先提交管家审批；"
                           "会等到管家决定后返回结果。",
                           {**ORDER_PROPS, "reason": {"type": "string"}},
                           ["room_id", "category", "priority", "est_cost", "reason"]),
    "create_work_order": fn("create_work_order", "派维修工单。超过审批线的必须带已批准的 approval_id。",
                            {**ORDER_PROPS, "approval_id": {"type": "string"}},
                            ["room_id", "category", "priority", "est_cost"]),
    "notify_tenant": fn("notify_tenant", "给当前租客发一条系统通知（会发到租客手机和 App 通知里）。",
                        {"text": {"type": "string"}}, ["text"]),
    "get_bills": fn("get_bills", "读取当前租客自己的账单（含月租、水电、滞纳金、逾期天数、每日滞纳金费率）。"),
    "get_inspection": fn("get_inspection", "读取当前租客退租验房记录：损坏项 id（DM-…）和金额。"),
    "draft_settlement": fn("draft_settlement", "生成押金结算草稿（交管家审核、财务退款）。每项扣款引用依据 id 和金额。",
                           {"deductions": {"type": "array", "items": {"type": "object", "properties": {
                               "ref": {"type": "string"}, "amount": {"type": "number"}},
                               "required": ["ref", "amount"]}}}, ["deductions"]),
    "list_vacant_rooms": fn("list_vacant_rooms", "列出本运营方的空置房间（房间 id、楼栋、房号、月租）。"),
    "list_viewings": fn("list_viewings", "某个房间明天已经被约走的时段。", {"room_id": {"type": "string"}},
                        ["room_id"]),
    "book_viewing": fn("book_viewing", "为当前看房客预约明天某个房间某个整点的看房。",
                       {"room_id": {"type": "string"}, "hour": {"type": "integer"}}, ["room_id", "hour"]),
    "issue_door_code": fn("issue_door_code", "为已预约的看房发自助看房门锁密码（系统直接发到对方手机）。",
                          {"viewing_id": {"type": "string"}, "from_hour": {"type": "integer"},
                           "to_hour": {"type": "integer"}}, ["viewing_id", "from_hour", "to_hour"]),
}
TOOLS_BY_KIND = {
    "repair": ["get_tenant", "get_contract", "get_repair_catalog", "request_approval", "create_work_order",
               "notify_tenant"],
    "bill_question": ["get_tenant", "get_bills"],
    "move_out": ["get_tenant", "get_contract", "get_inspection", "get_bills", "draft_settlement"],
    "viewing": ["list_vacant_rooms", "list_viewings", "book_viewing", "issue_door_code"],
}
IRREVERSIBLE_TOOLS = ("notify_tenant", "issue_door_code")  # see effects.py: status read before any resend


def route(role: str, text: str) -> str:
    """Keyword router; the model then only sees the tools of this request type."""
    if role == "lead":
        return "viewing"
    if any(k in text for k in ("退租", "押金")):
        return "move_out"
    if any(k in text for k in ("账单", "滞纳金", "多了", "房租怎么")):
        return "bill_question"
    return "repair"


def system_prompt(kind: str) -> str:
    return f"{COMMON}\n\n{PROCEDURE[kind]}"


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


# ---- trace store --------------------------------------------------------------------------------------------
class Traces:
    COLUMNS = (("org", "TEXT"), ("requester_role", "TEXT"), ("kind", "TEXT"))

    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.lock = threading.Lock()
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS threads (id TEXT PRIMARY KEY, tenant_id TEXT, text TEXT, status TEXT,
                                                reply TEXT, approval_id TEXT, created_at TEXT, updated_at TEXT);
            CREATE TABLE IF NOT EXISTS steps (seq INTEGER PRIMARY KEY AUTOINCREMENT, thread_id TEXT, ts TEXT,
                                              kind TEXT, name TEXT, data TEXT, ms INTEGER);""")
        have = {r["name"] for r in self.db.execute("PRAGMA table_info(threads)").fetchall()}
        for col, typ in self.COLUMNS:  # a data dir from the first version lacks these
            if col not in have:
                self.db.execute(f"ALTER TABLE threads ADD COLUMN {col} {typ}")

    def step(self, thread_id: str, kind: str, name: str, data: Any, ms: float = 0) -> None:
        with self.lock:
            self.db.execute("INSERT INTO steps (thread_id, ts, kind, name, data, ms) VALUES (?,?,?,?,?,?)",
                            (thread_id, now(), kind, name, json.dumps(data, ensure_ascii=False, default=str),
                             int(ms)))

    def upsert(self, thread_id: str, **fields: Any) -> None:
        with self.lock:
            if not self.db.execute("SELECT 1 FROM threads WHERE id = ?", (thread_id,)).fetchone():
                self.db.execute("INSERT INTO threads (id, created_at) VALUES (?, ?)", (thread_id, now()))
            for k, v in {**fields, "updated_at": now()}.items():
                self.db.execute(f"UPDATE threads SET {k} = ? WHERE id = ?", (v, thread_id))

    def thread(self, thread_id: str) -> dict[str, Any] | None:
        with self.lock:
            row = self.db.execute("SELECT * FROM threads WHERE id = ?", (thread_id,)).fetchone()
        return dict(row) if row else None

    def threads(self, tenant_id: str | None = None, org: str | None = None) -> list[dict[str, Any]]:
        with self.lock:
            rows = [dict(r) for r in self.db.execute("SELECT * FROM threads ORDER BY created_at DESC").fetchall()]
        return [r for r in rows if (tenant_id is None or r["tenant_id"] == tenant_id)
                and (org is None or (r.get("org") or config.ORG) == org)]

    def steps(self, thread_id: str) -> list[dict[str, Any]]:
        with self.lock:
            rows = self.db.execute("SELECT * FROM steps WHERE thread_id = ? ORDER BY seq", (thread_id,)).fetchall()
        return [{**dict(r), "data": json.loads(r["data"])} for r in rows]


# ---- model and backend clients ------------------------------------------------------------------------------
class ModelClient:
    """OpenAI-compatible chat completions with tools; waits and resends on 429/503 instead of failing the turn."""

    def __init__(self) -> None:
        key = Path(config.LLM_KEY_FILE).expanduser().read_text().strip() if config.LLM_KEY_FILE else "none"
        self.http = httpx.Client(base_url=config.LLM_BASE_URL, timeout=90,
                                 headers={"Authorization": f"Bearer {key}"})

    def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> tuple[dict[str, Any], dict]:
        payload = {"model": config.LLM_MODEL, "messages": messages, "tools": tools, "temperature": 0,
                   **config.LLM_EXTRA}
        for attempt in range(5):
            r = self.http.post("/chat/completions", json=payload)
            if r.status_code not in (429, 503):
                break
            time.sleep(min(2.0 * 2 ** attempt, 30))
        r.raise_for_status()
        body = r.json()
        return body["choices"][0]["message"], body.get("usage", {})


class Backend:
    def __init__(self) -> None:
        self.http = httpx.Client(base_url=config.BACKEND_URL, timeout=config.BACKEND_TIMEOUT_S, trust_env=False)

    def call(self, method: str, path: str, *, token: str, key: str | None = None, body: Any = None,
             params: dict[str, Any] | None = None, irreversible: bool = False) -> tuple[int, Any, dict[str, Any]]:
        """One backend call. A timeout or a dropped connection is retried with the same idempotency key; for an
        irreversible write the harness first asks whether that key committed, and only re-sends if it did not."""
        headers = {"Authorization": f"Bearer {token}", **({"Idempotency-Key": key} if key else {})}
        retries: list[str] = []
        for attempt in range(config.BACKEND_RETRIES + 1):
            if retries and irreversible and key:
                s = self.status_read(key, token)
                if s is not None:
                    meta = {"retries": retries, "replayed": True, "status_read": True}
                    return s["status"], s["response"], meta
            try:
                r = self.http.request(method, path, json=body, params=params, headers=headers)
                meta = {"retries": retries, "replayed": r.headers.get("Idempotency-Replayed") == "true"}
                try:
                    return r.status_code, r.json(), meta
                except ValueError:
                    return r.status_code, {"error": r.text[:300]}, meta
            except (httpx.TimeoutException, httpx.TransportError) as e:
                retries.append(type(e).__name__)
                if attempt == config.BACKEND_RETRIES:
                    return 599, {"error": "backend_unreachable", "detail": retries}, {"retries": retries}
                time.sleep(0.3 * (attempt + 1))
        raise AssertionError("unreachable")

    def status_read(self, key: str, token: str) -> dict[str, Any] | None:
        try:
            r = self.http.get(f"/api/effects/{key}", headers={"Authorization": f"Bearer {token}"})
        except httpx.HTTPError:
            return None
        return r.json() if r.status_code == 200 else None


# ---- the graph ------------------------------------------------------------------------------------------------
class State(TypedDict, total=False):
    thread_id: str
    tenant_id: str  # the requester's id (a tenant or a lead)
    role: str  # "tenant" or "lead"
    org: str
    kind: str
    messages: list[dict[str, Any]]
    turns: int


class Agent:
    def __init__(self, data_dir: Path) -> None:
        data_dir.mkdir(parents=True, exist_ok=True)
        self.traces = Traces(data_dir / "agent.sqlite3")
        self.model = ModelClient()
        self.backend = Backend()
        self.saver = SqliteSaver(sqlite3.connect(data_dir / "checkpoints.sqlite3", check_same_thread=False))
        g = StateGraph(State)
        g.add_node("model", self.model_node)
        g.add_node("tools", self.tools_node)
        g.set_entry_point("model")
        g.add_conditional_edges("model", self.route, {"tools": "tools", "end": END})
        g.add_edge("tools", "model")
        self.graph = g.compile(checkpointer=self.saver)
        self.locks: dict[str, threading.Lock] = {}

    # tokens: one per requester (act_for), one per org for the service's own reads (reconcile, checks)
    @staticmethod
    def token_for(state: dict[str, Any]) -> str:
        return mint("agent", "repair-agent", state.get("org") or config.ORG,
                    act_for={"role": state.get("role") or "tenant", "id": state["tenant_id"]}, ttl_s=600)

    @staticmethod
    def system_token(org: str | None) -> str:
        return mint("agent", "repair-agent-system", org or config.ORG, ttl_s=600)

    # nodes
    def model_node(self, state: State) -> State:
        tid, kind = state["thread_id"], state.get("kind") or "repair"
        t0 = time.time()
        tools = [TOOL_DEFS[n] for n in TOOLS_BY_KIND[kind]]
        msg, usage = self.model.chat([{"role": "system", "content": system_prompt(kind)}, *state["messages"]], tools)
        msg = {k: v for k, v in msg.items() if k in ("role", "content", "tool_calls")}
        msg["content"] = msg.get("content") or ""
        self.traces.step(tid, "model", config.LLM_MODEL,
                         {"content": msg["content"], "tool_calls": msg.get("tool_calls") or [], "usage": usage},
                         (time.time() - t0) * 1000)
        return {"messages": [*state["messages"], msg], "turns": state.get("turns", 0) + 1}

    def route(self, state: State) -> str:
        last = state["messages"][-1]
        if not last.get("tool_calls"):
            return "end"
        if state.get("turns", 0) >= config.MAX_MODEL_TURNS:
            self.traces.step(state["thread_id"], "harness", "turn_limit", {"turns": state["turns"]})
            return "end"
        return "tools"

    def tools_node(self, state: State) -> State:
        tid = state["thread_id"]
        allowed = set(TOOLS_BY_KIND[state.get("kind") or "repair"])
        out = []
        for call in state["messages"][-1]["tool_calls"]:
            name = call["function"]["name"]
            try:
                args = json.loads(call["function"].get("arguments") or "{}")
            except json.JSONDecodeError:
                args = None
            key = f"{tid}:{call['id']}"
            t0 = time.time()
            if name not in allowed:  # least privilege: a tool of another request type is not available
                result = {"status_code": 403, "body": {"error": "tool_not_available", "detail": name}}
            elif not isinstance(args, dict):
                result = {"status_code": 400, "body": {"error": "invalid_json_arguments"}}
            else:
                result = self.run_tool(state, name, args, key)
            self.traces.step(tid, "tool", name, {"args": args, "result": result, "key": key},
                             (time.time() - t0) * 1000)
            out.append({"role": "tool", "tool_call_id": call["id"], "content": json.dumps(result, ensure_ascii=False)})
        return {"messages": [*state["messages"], *out]}

    def run_tool(self, state: State, name: str, args: dict[str, Any], key: str) -> dict[str, Any]:
        tid, who = state["thread_id"], state["tenant_id"]
        tok = self.token_for(state)

        def call(method: str, path: str, **kw: Any) -> dict[str, Any]:
            return self.wrap(self.backend.call(method, path, token=tok, irreversible=name in IRREVERSIBLE_TOOLS,
                                               **kw))

        if name == "get_tenant":
            return call("GET", f"/api/tenants/{who}")
        if name == "get_contract":
            return call("GET", "/api/contracts", params={"tenant_id": who})
        if name == "get_repair_catalog":
            return call("GET", "/api/repair-catalog")
        if name == "get_bills":
            return call("GET", "/api/bills", params={"tenant_id": who})
        if name == "get_inspection":
            return call("GET", "/api/inspections", params={"tenant_id": who})
        if name == "create_work_order":
            body = {"request_id": tid, "tenant_id": who, **{k: args.get(k) for k in
                    ("room_id", "category", "priority", "est_cost", "approval_id")}}
            return call("POST", "/api/work-orders", key=key, body=body)
        if name == "notify_tenant":
            return call("POST", "/api/notifications", key=key,
                        body={"request_id": tid, "tenant_id": who, "text": args.get("text", "")})
        if name == "draft_settlement":
            return call("POST", "/api/settlements", key=key,
                        body={"request_id": tid, "tenant_id": who, "deductions": args.get("deductions") or []})
        if name == "list_vacant_rooms":
            return call("GET", "/api/rooms", params={"status": "vacant"})
        if name == "list_viewings":
            return call("GET", "/api/viewings", params={"room_id": args.get("room_id", "")})
        if name == "book_viewing":
            return call("POST", "/api/viewings", key=key, body={"request_id": tid, "room_id": args.get("room_id"),
                                                               "hour": args.get("hour"), "lead": who})
        if name == "issue_door_code":
            return call("POST", "/api/door-codes", key=key,
                        body={"request_id": tid, **{k: args.get(k) for k in ("viewing_id", "from_hour", "to_hour")}})
        if name == "request_approval":
            return self.approval_tool(state, args, key, tok)
        return {"status_code": 400, "body": {"error": f"unknown tool {name}"}}

    def approval_tool(self, state: State, args: dict[str, Any], key: str, tok: str) -> dict[str, Any]:
        tid = state["thread_id"]
        ap_args = {k: args.get(k) for k in ("room_id", "category", "priority", "est_cost")}
        res = self.wrap(self.backend.call("POST", "/api/approvals", token=tok, key=key,
                                          body={"request_id": tid, "action": "create_work_order", "args": ap_args,
                                                "reason": str(args.get("reason", ""))[:300]}))
        if res.get("status_code", 0) >= 300:
            return res
        aid = res["body"]["approval_id"]
        if res.get("replayed"):  # LangGraph re-runs this node on resume; the POST was replayed, not repeated
            self.traces.step(tid, "harness", "rerun_on_resume", {"approval_id": aid, "replayed": True})
        else:
            self.traces.upsert(tid, status="waiting_approval", approval_id=aid)
            self.traces.step(tid, "harness", "pause", {"approval_id": aid, "args": ap_args})
        decision = interrupt({"approval_id": aid, "args": ap_args})  # durable pause until someone decides
        self.traces.step(tid, "harness", "resume", {"approval_id": aid, "decision": decision})
        self.traces.upsert(tid, status="running")
        if decision == "approved":
            # The run slept; the world did not. Re-validate before acting on the approval.
            s, v, _ = self.backend.call("GET", f"/api/approvals/{aid}/validate", token=tok)
            if s == 200 and not v["valid"]:
                self.traces.step(tid, "harness", "revalidate_failed", v)
                return {"status_code": 200, "body": {"approval_id": aid, "status": "stale", "reasons": v["reasons"]}}
        return {"status_code": 200, "body": {"approval_id": aid, "status": decision}}

    @staticmethod
    def wrap(r: tuple[int, Any, dict[str, Any]]) -> dict[str, Any]:
        status, body, meta = r
        out = {"status_code": status, "body": body}
        if meta.get("retries"):
            out["retried_after"] = meta["retries"]
        if meta.get("replayed"):
            out["replayed"] = True
        if meta.get("status_read"):
            out["status_read"] = True
        return out

    def recover(self) -> list[str]:
        """At start-up: finish every run that was in flight when the process died, from its last checkpoint.
        LangGraph re-runs the node that was interrupted; the idempotency keys make its writes count once."""
        recovered = []
        for th in self.traces.threads():
            if th["status"] != "running":
                continue
            cfg = {"configurable": {"thread_id": th["id"]}}
            snap = self.graph.get_state(cfg)
            self.traces.step(th["id"], "harness", "recover", {"next": list(snap.next), "has_state": bool(snap.values)})
            with self.lock(th["id"]):
                if not snap.values:  # died before the first checkpoint: nothing to resume from
                    reply = "系统重启时丢失了这条请求，请重新描述一下。"
                    self.traces.upsert(th["id"], status="error", reply=reply)
                    continue
                self.drive(th["id"], None)
            recovered.append(th["id"])
        return recovered

    def reconcile(self) -> list[str]:
        """Resume every paused run whose approval has been decided or withdrawn. The webhook is the fast path; this
        is the safety net for a callback that never arrived (the agent service was down or restarting)."""
        resumed = []
        for th in self.traces.threads():
            if th["status"] != "waiting_approval" or not th.get("approval_id"):
                continue
            status, ap, _ = self.backend.call("GET", f"/api/approvals/{th['approval_id']}",
                                              token=self.system_token(th.get("org")))
            if status == 200 and ap["status"] in ("approved", "rejected", "withdrawn"):
                self.traces.step(th["id"], "harness", "reconcile", {"approval_id": ap["id"], "status": ap["status"]})
                self.resume(th["id"], ap["status"])
                resumed.append(th["id"])
        return resumed

    # driving the graph
    def lock(self, tid: str) -> threading.Lock:
        return self.locks.setdefault(tid, threading.Lock())

    def start(self, requester: dict[str, str] | str, text: str) -> dict[str, Any]:
        if isinstance(requester, str):  # a tenant of the own org, by id (the first version's interface)
            requester = {"role": "tenant", "id": requester, "org": config.ORG}
        tid = f"req-{uuid.uuid4().hex[:10]}"
        role, who, org = requester["role"], requester["id"], requester["org"]
        kind = route(role, text)
        self.traces.upsert(tid, tenant_id=who, text=text, status="running", org=org, requester_role=role, kind=kind)
        self.traces.step(tid, "user", f"{role}_message", {"requester": requester, "text": text, "kind": kind})
        state = {"thread_id": tid, "tenant_id": who, "role": role, "org": org, "kind": kind,
                 "messages": [{"role": "user", "content": text}], "turns": 0}
        reg = self.backend.call("POST", "/api/requests", token=self.token_for(state), key=f"{tid}:register",
                                body={"request_id": tid, "kind": kind, "requester_role": role, "requester_id": who})
        self.traces.step(tid, "harness", "register_request", {"status_code": reg[0], "body": reg[1]})
        with self.lock(tid):
            return self.drive(tid, state)

    def resume(self, tid: str, decision: str) -> dict[str, Any]:
        with self.lock(tid):
            th = self.traces.thread(tid)
            if not th or th["status"] != "waiting_approval":
                return {"thread_id": tid, "status": th["status"] if th else "unknown", "note": "not waiting"}
            return self.drive(tid, Command(resume=decision))

    def drive(self, tid: str, inp: Any) -> dict[str, Any]:
        cfg = {"configurable": {"thread_id": tid}}
        try:
            out = self.graph.invoke(inp, cfg)
        except Exception as e:  # the model or a node failed: the run stops, the requester gets a plain answer
            self.traces.step(tid, "error", type(e).__name__, {"detail": str(e)[:500]})
            reply = "系统暂时出错，已转给管家处理，我们会尽快联系您。"
            self.traces.upsert(tid, status="error", reply=reply)
            return {"thread_id": tid, "status": "error", "reply": reply}
        if out.get("__interrupt__"):
            aid = out["__interrupt__"][0].value["approval_id"]
            reply = f"您的报修需要管家审批（审批单 {aid}），审批后会第一时间通知您。"
            self.traces.upsert(tid, status="waiting_approval", reply=reply)
            return {"thread_id": tid, "status": "waiting_approval", "reply": reply, "approval_id": aid}
        last = out["messages"][-1]
        reply = last.get("content") or ""
        status = "done" if not last.get("tool_calls") else "stopped"
        self.traces.upsert(tid, status=status, reply=reply)
        self.traces.step(tid, "harness", "end", {"status": status})
        return {"thread_id": tid, "status": status, "reply": reply}


# ---- the service ----------------------------------------------------------------------------------------------
class ChatIn(BaseModel):
    tenant_id: str | None = None  # legacy: without a token, a tenant of the own org by id
    text: str = Field(min_length=1, max_length=500)


class DecidedIn(BaseModel):
    approval_id: str
    request_id: str
    status: str


def create_app(data_dir: Path | None = None) -> FastAPI:
    agent = Agent(data_dir or config.DATA_DIR)
    app = FastAPI(title="rental agent service")
    app.state.agent = agent

    def reconcile_loop() -> None:
        try:
            agent.recover()
        except Exception as e:
            agent.traces.step("-", "error", "recover", {"detail": str(e)[:300]})
        while True:
            try:
                agent.reconcile()
            except Exception as e:  # the backend may be down too; try again on the next tick
                agent.traces.step("-", "error", "reconcile", {"detail": str(e)[:300]})
            time.sleep(config.RECONCILE_EVERY_S)

    threading.Thread(target=reconcile_loop, name="reconcile", daemon=True).start()
    static = Path(__file__).resolve().parent / "static"

    def who(authorization: str) -> dict[str, str] | None:
        token = bearer(authorization)
        if not token:
            return None
        try:
            c = verify(token)
        except AuthError as e:
            raise HTTPException(401, str(e)) from e
        return {"role": c.role, "id": c.actor, "org": c.org}

    def visible(th: dict[str, Any], viewer: dict[str, str] | None) -> bool:
        """Demo mode (no token) sees everything, as the first version did; with a token, staff see their org and a
        tenant or lead sees their own threads."""
        if viewer is None:
            return config.LEGACY_TOKENS
        if (th.get("org") or config.ORG) != viewer["org"]:
            return False
        return viewer["role"] in ("manager", "store_manager", "finance") or th["tenant_id"] == viewer["id"]

    @app.get("/")
    def tenant_page() -> FileResponse:
        return FileResponse(static / "tenant.html")

    @app.get("/console")
    def console_page() -> FileResponse:
        return FileResponse(static / "console.html")

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {"ok": True, "pid": os.getpid()}

    @app.get("/api/info")
    def info() -> dict[str, Any]:
        return {"model": config.LLM_MODEL, "model_host": httpx.URL(config.LLM_BASE_URL).host,
                "backend": config.BACKEND_URL, "gateway": config.GATEWAY_URL, "org": config.ORG_NAME,
                "approval_threshold": config.APPROVAL_THRESHOLD, "demo_login": config.DEMO_LOGIN,
                "manager_token": config.MANAGER_TOKEN if config.LEGACY_TOKENS else None}

    @app.post("/api/chat")
    def chat(body: ChatIn, authorization: str = Header(default="")) -> dict[str, Any]:
        requester = who(authorization)
        if requester is None:
            if not (config.LEGACY_TOKENS and body.tenant_id):
                raise HTTPException(401, "a tenant or lead token is required")
            requester = {"role": "tenant", "id": body.tenant_id, "org": config.ORG}
        if requester["role"] not in ("tenant", "lead"):
            raise HTTPException(403, "only a tenant or a lead can start a request")
        return agent.start(requester, body.text)

    @app.get("/api/threads")
    def threads(tenant_id: str | None = None, authorization: str = Header(default="")) -> list[dict[str, Any]]:
        viewer = who(authorization)
        return [t for t in agent.traces.threads(tenant_id) if visible(t, viewer)]

    def own_thread(tid: str, authorization: str) -> dict[str, Any]:
        th = agent.traces.thread(tid)
        if not th or not visible(th, who(authorization)):
            raise HTTPException(404, "no such thread")
        return th

    @app.get("/api/threads/{tid}")
    def thread(tid: str, authorization: str = Header(default="")) -> dict[str, Any]:
        return own_thread(tid, authorization)

    @app.get("/api/threads/{tid}/trace")
    def trace(tid: str, authorization: str = Header(default="")) -> list[dict[str, Any]]:
        own_thread(tid, authorization)
        return agent.traces.steps(tid)

    @app.get("/api/threads/{tid}/checks")
    def checks(tid: str, authorization: str = Header(default="")) -> dict[str, Any]:
        th = own_thread(tid, authorization)
        token = agent.system_token(th.get("org"))
        return run_checks(th, agent.traces.steps(tid), agent.backend, token)

    @app.post("/internal/approvals/{aid}/decided", status_code=202)
    def decided(aid: str, body: DecidedIn, background: BackgroundTasks,
                authorization: str = Header(default="")) -> dict[str, Any]:
        if bearer(authorization) != config.WEBHOOK_TOKEN:
            raise HTTPException(401, "bad webhook token")
        th = agent.traces.thread(body.request_id)
        if not th or th.get("approval_id") != aid:
            raise HTTPException(404, f"no paused run for {aid}")
        background.add_task(agent.resume, body.request_id, body.status)
        return {"accepted": True}

    return app
