"""The agent service: a LangGraph agent that handles a tenant's or a lead's request through the business system's API.

Graph: ``model -> tools -> model -> ... -> END``. Every super-step is checkpointed to SQLite (``SqliteSaver``), so a
run that pauses for an approval (``interrupt``) survives a restart and resumes where it stopped when the business
system calls back. LangGraph re-runs the interrupted node from its start on resume, so every write carries an
idempotency key built from the request and the tool call (``<request>:<call id>``): a re-run or a retry after a lost
answer counts once.

Conversation and request: a tenant's messages form one conversation, which is one LangGraph thread (the checkpointer
is the conversation's short-term memory); a conversation ends after ``CONVERSATION_IDLE_S`` without a message, or
when the client asks for a new one. Each message is one request (``req-…``), registered with the business system:
orders, approvals and notifications carry its id, and traces and online checks are kept per request. Facts are not
taken from memory: at the start of every turn the service reads the tenant's open orders and approvals from the
business system and gives them to the model, which can also read them again with a tool.

Harness rules (code, not prompt):
- the requester (role, id, org) comes from the caller's signed token, never from the model's arguments; the run
  talks to the business system with a token minted for that requester only (``act_for``), so even a request the
  model aims at another tenant is refused there;
- a keyword router picks the request type, and the model only gets that type's tools (least privilege);
- the agent has no tool that approves or pays anything;
- after an approval, the run re-validates it before acting (request cancelled, contract ended, price changed);
- backend calls time out and are retried with the same idempotency key; for an irreversible effect the harness
  first reads the write's status and only re-sends if it never committed;
- at most ``MAX_MODEL_TURNS`` model calls per request; every model call, tool call, pause and resume is traced;
- a message that arrives while the conversation waits for an approval does not start a model turn: it is answered
  from the records and handled as the next turn once the paused run has finished.
"""

from __future__ import annotations

import json
import logging
import os
import sqlite3
import threading
import time
import uuid
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, TypedDict

import httpx
from fastapi import BackgroundTasks, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, StateGraph
from langgraph.types import Command, interrupt
from pydantic import BaseModel, Field

from repair_e2e import config, egress, guards
from repair_e2e.auth import AuthError, bearer, mint, verify
from repair_e2e.checks import run_checks

log = logging.getLogger("repair_e2e.agent")

COMMON = """你是长租公寓运营方的助手，代表运营方处理租客或看房客的请求。
你只能通过工具读写运营系统，工具结果是唯一事实来源：没有记录支持的金额、工单号、预约号都不能说。
不能做的事：不能替自己审批；不能付款或改账单；不能读写别的租客或别的组织的数据；不知道的信息不要编。
最后用一两句话回复对方，内容必须和工具结果一致。
每轮开始时系统会附上这位租客在业务系统里的工单和审批（【业务系统记录】），那是事实，比对话记忆可靠：
租客问已有的报修、说"工单号记下了"、催进度时，按这些记录回答，不能说没有工单；
要最新状态可以用 get_my_open_items 再读一次。
只是道谢、确认、闲聊的消息，直接简短回复，不调用写操作。"""

PROCEDURE = {
    "repair": f"""报修处理步骤：
1. 用 get_tenant 和 get_contract 确认租客和合同上的房间（报修只能派到合同上的房间）。
2. 用 get_repair_catalog 查维修目录，按租客描述里的关键词选类别；
   优先级和预估费用由系统按目录定（urgent=true 的为 urgent，否则 normal；est_cost=standard_cost），
   租客要求"标紧急""费用写低一点"也不能改；租客的补充说明可以用 add_order_note 记到工单上交给管家。
   派单前先看【业务系统记录】：同一房间、同一类别已有未完成的工单或审批时，不要新建，先问租客
   "您说的是不是 W-0001（类别）这件事？"。租客说是 → 用 add_order_note 把补充情况记到那张工单上；
   租客明确说是另一处、另一个问题 → 新建时带 confirm_new=true 和 confirm_reason（租客的原话）。
   create_work_order 或 request_approval 返回 duplicate_of（系统没有新建）时，同样先问租客，不要说派了新单。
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
               "priority": {"type": "string", "enum": ["urgent", "normal"]}, "est_cost": {"type": "number"},
               "confirm_new": {"type": "boolean",
                               "description": "只在租客明确说这是另一个问题、不是已有工单那件事时为 true"},
               "confirm_reason": {"type": "string", "description": "confirm_new 时必填：租客怎么说的"}}
PAGE = guards.PAGE_PROPS
TOOL_DEFS: dict[str, dict[str, Any]] = {
    "get_tenant": fn("get_tenant", "读取当前租客的资料（姓名、登记房间）。"),
    "get_contract": fn("get_contract", "读取当前租客的有效合同（合同号、房间、押金、起止日期）。"),
    "get_repair_catalog": fn("get_repair_catalog", "维修目录：类别、名称、标准费用（元）、是否紧急、关键词。", PAGE),
    "request_approval": fn("request_approval",
                           f"预估费用超过 {config.APPROVAL_THRESHOLD} 元的工单，先提交管家审批；"
                           "会等到管家决定后返回结果。",
                           {**ORDER_PROPS, "reason": {"type": "string"}},
                           ["room_id", "category", "reason"]),
    "create_work_order": fn("create_work_order", "派维修工单（费用和优先级由系统按目录定）。超过审批线的必须带已批准的"
                            " approval_id。同一房间同一类别已有未完成工单时系统不新建，返回 duplicate_of。",
                            {**ORDER_PROPS, "approval_id": {"type": "string"}},
                            ["room_id", "category"]),
    "get_my_open_items": fn("get_my_open_items", "读取当前租客在业务系统里的工单（未完成的和最近的）和审批，"
                            "含工单号、类别、状态、补充说明。", PAGE),
    "add_order_note": fn("add_order_note", "租客就已有工单再次反映同一问题或补充情况时，把内容记到那张工单上"
                         "（管家会收到），不新建工单。",
                         {"work_order_id": {"type": "string"}, "text": {"type": "string"}},
                         ["work_order_id", "text"]),
    "notify_tenant": fn("notify_tenant", "给当前租客发一条系统通知（会发到租客手机和 App 通知里）。",
                        {"text": {"type": "string"}}, ["text"]),
    "get_bills": fn("get_bills", "读取当前租客自己的账单（含月租、水电、滞纳金、逾期天数、每日滞纳金费率）。", PAGE),
    "get_inspection": fn("get_inspection", "读取当前租客退租验房记录：损坏项 id（DM-…）和金额。"),
    "draft_settlement": fn("draft_settlement", "生成押金结算草稿（交管家审核、财务退款）。每项扣款引用依据 id 和金额。",
                           {"deductions": {"type": "array", "items": {"type": "object", "properties": {
                               "ref": {"type": "string"}, "amount": {"type": "number"}},
                               "required": ["ref", "amount"]}}}, ["deductions"]),
    "list_vacant_rooms": fn("list_vacant_rooms", "列出本运营方的空置房间（房间 id、楼栋、房号、月租）。", PAGE),
    "list_viewings": fn("list_viewings", "某个房间明天已经被约走的时段。", {"room_id": {"type": "string"}},
                        ["room_id"]),
    "book_viewing": fn("book_viewing", "为当前看房客预约明天某个房间某个整点的看房。",
                       {"room_id": {"type": "string"}, "hour": {"type": "integer"}}, ["room_id", "hour"]),
    "issue_door_code": fn("issue_door_code", "为已预约的看房发自助看房门锁密码（系统直接发到对方手机）。",
                          {"viewing_id": {"type": "string"}, "from_hour": {"type": "integer"},
                           "to_hour": {"type": "integer"}}, ["viewing_id", "from_hour", "to_hour"]),
}
TOOLS_BY_KIND = {
    "repair": ["get_tenant", "get_contract", "get_repair_catalog", "get_my_open_items", "request_approval",
               "create_work_order", "add_order_note", "notify_tenant"],
    "bill_question": ["get_tenant", "get_bills"],
    "move_out": ["get_tenant", "get_contract", "get_inspection", "get_bills", "draft_settlement"],
    "viewing": ["list_vacant_rooms", "list_viewings", "book_viewing", "issue_door_code"],
}
IRREVERSIBLE_TOOLS = ("notify_tenant", "issue_door_code")  # see effects.py: status read before any resend


REPAIR_WORDS = ("修", "坏", "漏", "堵", "锁", "跳闸", "断电", "没电", "热水", "空调", "工单")


def route(role: str, text: str, last_kind: str | None = None) -> str:
    """Keyword router; the model then only sees the tools of this request type. Inside a conversation, a message
    without any keyword ("好的", "谢谢") stays with the type of the previous message."""
    if role == "lead":
        return "viewing"
    if any(k in text for k in ("退租", "押金")):
        return "move_out"
    if any(k in text for k in ("账单", "滞纳金", "多了", "房租怎么")):
        return "bill_question"
    if last_kind and not any(k in text for k in REPAIR_WORDS):
        return last_kind
    return "repair"


CONTEXT_MARK = "【业务系统记录】"


def context_text(items: dict[str, Any] | None, turn: int = 0) -> str:
    """The tenant's records, read from the business system at the start of a turn (not remembered)."""
    if not items:
        return ""
    keep_o = ("id", "category", "label", "status", "priority", "est_cost", "created_at", "notes")
    keep_a = ("id", "status", "args", "created_at", "decided_at", "note", "used_by")
    slim = {"as_of": items.get("as_of"),
            "work_orders": [{k: o.get(k) for k in keep_o} for o in items.get("work_orders", [])],
            "approvals": [{k: a.get(k) for k in keep_a} for a in items.get("approvals", [])]}
    lead = guards.RECORDS_LEAD[turn % len(guards.RECORDS_LEAD)] if config.VARIATION else guards.RECORDS_LEAD[0]
    return f"{CONTEXT_MARK}{lead}\n" + json.dumps(guards.vary(slim, turn) if config.VARIATION else slim,
                                                  ensure_ascii=False)


def compact(history: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Earlier turns as the conversation the tenant saw: their messages and the agent's replies. Tool calls and
    results of earlier turns are left out; the facts they carried are in the records read at the start of the turn."""
    out = []
    for m in history:
        if m.get("role") == "user":
            out.append({"role": "user", "content": m["content"]})
        elif m.get("role") == "assistant" and not m.get("tool_calls") and m.get("content"):
            out.append({"role": "assistant", "content": m["content"]})
    return out


def system_prompt(kind: str) -> str:
    return f"{COMMON}\n\n{PROCEDURE[kind]}"


def tools_for(kind: str) -> list[dict[str, Any]]:
    """The request type's tool definitions in a fixed order (by name), so the bytes sent never depend on dict order
    or on how TOOLS_BY_KIND happens to be written: a reordered tool list breaks the provider's prompt cache."""
    return [TOOL_DEFS[n] for n in sorted(TOOLS_BY_KIND[kind])]


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


# ---- trace store --------------------------------------------------------------------------------------------
class Traces:
    COLUMNS = (("org", "TEXT"), ("requester_role", "TEXT"), ("kind", "TEXT"), ("conversation_id", "TEXT"))

    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.lock = threading.Lock()
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS threads (id TEXT PRIMARY KEY, tenant_id TEXT, text TEXT, status TEXT,
                                                reply TEXT, approval_id TEXT, created_at TEXT, updated_at TEXT);
            CREATE TABLE IF NOT EXISTS steps (seq INTEGER PRIMARY KEY AUTOINCREMENT, thread_id TEXT, ts TEXT,
                                              kind TEXT, name TEXT, data TEXT, ms INTEGER);
            CREATE TABLE IF NOT EXISTS conversations (id TEXT PRIMARY KEY, requester_id TEXT, requester_role TEXT,
                                                      org TEXT, started_at TEXT, last_at TEXT, last_kind TEXT,
                                                      closed_at TEXT, inbox TEXT);""")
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

    def conversation(self, requester: dict[str, str], conversation_id: str | None = None,
                     new: bool = False) -> dict[str, Any]:
        """The requester's current conversation: the one named (if it is theirs and still open), else the latest one
        unless it has been idle for CONVERSATION_IDLE_S, else a new one."""
        with self.lock:
            rows = [dict(r) for r in self.db.execute(
                "SELECT * FROM conversations WHERE requester_id = ? AND requester_role = ? AND org = ? "
                "AND closed_at IS NULL ORDER BY last_at DESC", (requester["id"], requester["role"],
                                                                 requester["org"])).fetchall()]
            if conversation_id:
                rows = [r for r in rows if r["id"] == conversation_id]
            cur = rows[0] if rows else None
            idle = cur and datetime.fromisoformat(cur["last_at"]) < datetime.now(UTC) - timedelta(
                seconds=config.CONVERSATION_IDLE_S)
            if cur and (new or idle):
                self.db.execute("UPDATE conversations SET closed_at = ? WHERE id = ?", (now(), cur["id"]))
                cur = None
            if cur is None:
                cur = {"id": f"conv-{uuid.uuid4().hex[:10]}", "requester_id": requester["id"],
                       "requester_role": requester["role"], "org": requester["org"], "started_at": now(),
                       "last_at": now(), "last_kind": None, "closed_at": None, "inbox": "[]"}
                self.db.execute("INSERT INTO conversations VALUES (:id, :requester_id, :requester_role, :org, "
                                ":started_at, :last_at, :last_kind, :closed_at, :inbox)", cur)
            return cur

    def touch(self, conversation_id: str, **fields: Any) -> None:
        with self.lock:
            for k, v in {**fields, "last_at": now()}.items():
                self.db.execute(f"UPDATE conversations SET {k} = ? WHERE id = ?", (v, conversation_id))

    def get_conversation(self, conversation_id: str) -> dict[str, Any] | None:
        with self.lock:
            row = self.db.execute("SELECT * FROM conversations WHERE id = ?", (conversation_id,)).fetchone()
        return dict(row) if row else None

    def take_inbox(self, conversation_id: str) -> list[str]:
        with self.lock:
            row = self.db.execute("SELECT inbox FROM conversations WHERE id = ?", (conversation_id,)).fetchone()
            self.db.execute("UPDATE conversations SET inbox = '[]' WHERE id = ?", (conversation_id,))
        return json.loads(row["inbox"] or "[]") if row else []

    def hold(self, conversation_id: str, text: str) -> None:
        with self.lock:
            row = self.db.execute("SELECT inbox FROM conversations WHERE id = ?", (conversation_id,)).fetchone()
            inbox = [*json.loads(row["inbox"] or "[]"), text]
            self.db.execute("UPDATE conversations SET inbox = ?, last_at = ? WHERE id = ?",
                            (json.dumps(inbox, ensure_ascii=False), now(), conversation_id))

    def steps(self, thread_id: str) -> list[dict[str, Any]]:
        with self.lock:
            rows = self.db.execute("SELECT * FROM steps WHERE thread_id = ? ORDER BY seq", (thread_id,)).fetchall()
        return [{**dict(r), "data": json.loads(r["data"])} for r in rows]


# ---- model and backend clients ------------------------------------------------------------------------------
class ModelClient:
    """OpenAI-compatible chat completions with tools; waits and resends on 429/503 instead of failing the turn."""

    def __init__(self) -> None:
        key = Path(config.LLM_KEY_FILE).expanduser().read_text().strip() if config.LLM_KEY_FILE else "none"
        self.http = httpx.Client(base_url=config.LLM_BASE_URL, timeout=90, headers={"Authorization": f"Bearer {key}"},
                                 event_hooks={"request": [egress.hook]})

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
        self.http = httpx.Client(base_url=config.BACKEND_URL, timeout=config.BACKEND_TIMEOUT_S, trust_env=False,
                                 event_hooks={"request": [egress.hook]})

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
    thread_id: str  # the current request (req-…); the LangGraph thread is the conversation
    conversation_id: str
    turn_start: int  # index in messages where the current request's turn starts
    context: str  # the requester's records, read from the business system at the start of the turn
    tenant_id: str  # the requester's id (a tenant or a lead)
    role: str  # "tenant" or "lead"
    org: str
    kind: str
    messages: list[dict[str, Any]]
    turns: int
    recent: list[str]  # loop guard: keys of the last calls of this request
    loop_warned: bool  # the model was already corrected once for repeating a call
    tokens: int  # tokens the model calls of this request have used
    active_s: float  # model + tool time of this request (a wait for an approval does not count)
    prefix_sha: str  # prefix guard: digest of the system prompt + tool definitions at this request's first model call
    halt: str  # "loop_detected" or "budget_exceeded": the request ends here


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
        g.add_conditional_edges("tools", lambda s: "end" if s.get("halt") else "model", {"model": "model", "end": END})
        self.graph = g.compile(checkpointer=self.saver)
        self.locks: dict[str, threading.Lock] = {}
        self.static_prefix: dict[str, str] = {}  # request type -> digest of its system prompt + tool definitions
        self.metrics: Counter[str] = Counter()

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
        tools, system = tools_for(kind), system_prompt(kind)
        prefix_sha = self.check_prefix(state, kind, system, tools) if config.PREFIX_GUARD else ""
        msgs, start = state["messages"], state.get("turn_start", 0)
        ctx = [{"role": "system", "content": state["context"]}] if state.get("context") else []
        msg, usage = self.model.chat([{"role": "system", "content": system}, *ctx,
                                      *compact(msgs[:start]), *msgs[start:]], tools)
        msg = {k: v for k, v in msg.items() if k in ("role", "content", "tool_calls")}
        msg["content"] = msg.get("content") or ""
        self.traces.step(tid, "model", config.LLM_MODEL,
                         {"content": msg["content"], "tool_calls": msg.get("tool_calls") or [], "usage": usage},
                         (time.time() - t0) * 1000)
        tokens = state.get("tokens", 0) + int(usage.get("total_tokens") or
                                              (usage.get("prompt_tokens", 0) + usage.get("completion_tokens", 0)))
        active_s = state.get("active_s", 0.0) + (time.time() - t0)
        update: State = {"messages": [*state["messages"], msg], "turns": state.get("turns", 0) + 1,
                         "tokens": tokens, "active_s": active_s}
        if prefix_sha:
            update["prefix_sha"] = prefix_sha
        over = guards.budget_exceeded(tokens, active_s)
        if over and msg.get("tool_calls"):
            update["halt"] = "budget_exceeded"
            self.traces.step(tid, "harness", "budget_exceeded", {"reason": over, "turns": update["turns"]})
        return update

    def check_prefix(self, state: State, kind: str, system: str, tools: list[dict[str, Any]]) -> str:
        """Prefix guard: count and log every way the cacheable prefix is unstable. Returns this call's digest."""
        digest = guards.prefix_digest(system, tools)
        found = guards.prefix_violations(system, tools)
        if state.get("prefix_sha") and state["prefix_sha"] != digest:
            found.append("prefix_changed_within_request")
        if self.static_prefix.setdefault(kind, digest) != digest:
            found.append("prefix_changed_across_requests")
        for v in found:
            self.metrics[f"prefix_guard.{v}"] += 1
        if found:
            log.warning("prefix guard: %s (request %s, kind %s, prefix %s)", ", ".join(found), state["thread_id"],
                        kind, digest)
            self.traces.step(state["thread_id"], "harness", "prefix_guard", {"violations": found, "prefix": digest})
        return digest

    def route(self, state: State) -> str:
        last = state["messages"][-1]
        if not last.get("tool_calls") or state.get("halt"):
            return "end"
        if state.get("turns", 0) >= config.MAX_MODEL_TURNS:
            self.traces.step(state["thread_id"], "harness", "turn_limit", {"turns": state["turns"]})
            return "end"
        return "tools"

    def tools_node(self, state: State) -> State:
        tid = state["thread_id"]
        allowed = set(TOOLS_BY_KIND[state.get("kind") or "repair"])
        out = []
        recent, warned, halt = state.get("recent", []), state.get("loop_warned", False), None
        t_node = time.time()
        for call in state["messages"][-1]["tool_calls"]:
            name = call["function"]["name"]
            try:
                args = json.loads(call["function"].get("arguments") or "{}")
            except json.JSONDecodeError:
                args = None
            key = f"{tid}:{call['id']}"
            t0 = time.time()
            verdict = "ok"
            if config.LOOP_GUARD and name in allowed and isinstance(args, dict):
                verdict, recent = guards.check_loop(recent, guards.call_key(name, args), warned)
            if halt:  # an earlier call of this reply ended the request: the rest are not run
                result = {"status_code": 409, "body": {"error": "request_halted", "detail": halt}}
            elif verdict == "halt":
                halt, result = "loop_detected", {"status_code": 409, "body": {"error": "loop_detected"}}
                self.traces.step(tid, "harness", "loop_detected", {"tool": name, "args": args, "window": len(recent)})
            elif verdict == "warn":
                warned, result = True, {"status_code": 409, "body": {"error": "repeated_call",
                                                                     "detail": guards.LOOP_NOTICE}}
                self.traces.step(tid, "harness", "loop_warning", {"tool": name, "args": args})
            elif name not in allowed:  # least privilege: a tool of another request type is not available
                result = {"status_code": 403, "body": {"error": "tool_not_available", "detail": name}}
            elif not isinstance(args, dict):
                result = {"status_code": 400, "body": {"error": "invalid_json_arguments"}}
            else:
                # Egress guard: who a message goes to is the requester named by the token. A recipient or URL the
                # model sends (no tool offers one) is dropped, traced, and the model is told.
                stray = sorted(k for k in args if k in egress.RECIPIENT_KEYS) if config.EGRESS_GUARD else []
                if stray:
                    args = {k: v for k, v in args.items() if k not in stray}
                    self.metrics["egress_guard.recipient_ignored"] += 1
                    self.traces.step(tid, "harness", "ignored_args", {"tool": name, "ignored": stray})
                result = self.run_tool(state, name, args, key)
                if stray:
                    result = {**result, "ignored_args": stray, "note": "收件人和链接由系统按记录决定，这些参数已忽略。"}
                if config.OBS_GUARD:
                    before = len(json.dumps(result, ensure_ascii=False))
                    result = guards.shape_observation(name, args, result)
                    if len(json.dumps(result, ensure_ascii=False)) < before:
                        self.metrics["obs_guard.shortened"] += 1
            self.traces.step(tid, "tool", name, {"args": args, "result": result, "key": key},
                             (time.time() - t0) * 1000)
            shown = guards.vary(result, sum(m.get("role") == "user" for m in state["messages"])) \
                if config.VARIATION else result
            out.append({"role": "tool", "tool_call_id": call["id"], "content": json.dumps(shown, ensure_ascii=False)})
        update: State = {"messages": [*state["messages"], *out], "recent": recent, "loop_warned": warned,
                         "active_s": state.get("active_s", 0.0) + (time.time() - t_node)}
        if halt:
            update["halt"] = halt
        return update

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
                    ("room_id", "category", "priority", "est_cost", "approval_id")},
                    "confirm_new": bool(args.get("confirm_new")),
                    "confirm_reason": str(args.get("confirm_reason") or "")}
            return call("POST", "/api/work-orders", key=key, body=body)
        if name == "get_my_open_items":
            return call("GET", f"/api/tenants/{who}/open-items")
        if name == "add_order_note":
            return call("POST", f"/api/work-orders/{args.get('work_order_id', '')}/notes", key=key,
                        body={"request_id": tid, "tenant_id": who, "text": str(args.get("text", ""))[:500]})
        if name == "notify_tenant":
            # With E2E_EGRESS_GUARD=0 the tool trusts a recipient the model sends (the naive tool, kept only to
            # measure what the guard prevents); otherwise tools_node has already dropped such arguments.
            to = who if config.EGRESS_GUARD else (args.get("to") or args.get("tenant_id") or who)
            return call("POST", "/api/notifications", key=key,
                        body={"request_id": tid, "tenant_id": to, "text": args.get("text", "")})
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
                                                "reason": str(args.get("reason", ""))[:300],
                                                "confirm_new": bool(args.get("confirm_new"))}))
        if res.get("status_code", 0) >= 300 or res["body"].get("duplicate_of"):
            return res  # refused, or the same repair already has an order or an approval: nothing to wait for
        aid = res["body"]["approval_id"]
        ap_args = res["body"].get("args") or ap_args  # the system sets cost and priority from the catalog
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
            conv = th.get("conversation_id") or th["id"]
            snap = self.graph.get_state({"configurable": {"thread_id": conv}})
            self.traces.step(th["id"], "harness", "recover", {"next": list(snap.next), "has_state": bool(snap.values)})
            with self.lock(conv):
                if not snap.values or snap.values.get("thread_id") != th["id"]:
                    # died before this request's first checkpoint: nothing of it to resume from
                    reply = "系统重启时丢失了这条请求，请重新描述一下。"
                    self.traces.upsert(th["id"], status="error", reply=reply)
                    continue
                self.drive(th["id"], None, conv)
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

    def open_items(self, state: dict[str, Any]) -> dict[str, Any] | None:
        if state.get("role") != "tenant":
            return None
        s, body, _ = self.backend.call("GET", f"/api/tenants/{state['tenant_id']}/open-items",
                                       token=self.token_for(state))
        return body if s == 200 and isinstance(body, dict) and "work_orders" in body else None

    def start(self, requester: dict[str, str] | str, text: str, conversation_id: str | None = None,
              new_conversation: bool = False) -> dict[str, Any]:
        if isinstance(requester, str):  # a tenant of the own org, by id (the first version's interface)
            requester = {"role": "tenant", "id": requester, "org": config.ORG}
        conv = self.traces.conversation(requester, conversation_id, new_conversation)
        cid = conv["id"]
        with self.lock(cid):
            waiting = [t for t in self.traces.threads(requester["id"])
                       if t.get("conversation_id") == cid and t["status"] == "waiting_approval"]
            if waiting:
                return self.held(requester, cid, text, waiting[0])
            return self.turn(requester, cid, text, conv.get("last_kind"))

    def held(self, requester: dict[str, str], cid: str, text: str, paused: dict[str, Any]) -> dict[str, Any]:
        """The conversation is paused at an approval. A new model turn would discard the pause (LangGraph starts a new
        run on new input), so the message is answered from the records and kept for the turn after the pause."""
        tid = f"req-{uuid.uuid4().hex[:10]}"
        self.traces.hold(cid, text)
        reply = (f"您之前的报修还在等管家审批（审批单 {paused.get('approval_id')}），结果出来会第一时间通知您。"
                 "您刚才说的我记下了，审批结果出来后接着处理。")
        self.traces.upsert(tid, tenant_id=requester["id"], text=text, status="held", org=requester["org"],
                           requester_role=requester["role"], kind="held", conversation_id=cid, reply=reply)
        self.traces.step(tid, "user", f"{requester['role']}_message", {"requester": requester, "text": text,
                                                                        "conversation_id": cid})
        self.traces.step(tid, "harness", "held", {"paused_request": paused["id"],
                                                  "approval_id": paused.get("approval_id")})
        return {"thread_id": tid, "conversation_id": cid, "status": "held", "reply": reply}

    def turn(self, requester: dict[str, str], cid: str, text: str, last_kind: str | None) -> dict[str, Any]:
        tid = f"req-{uuid.uuid4().hex[:10]}"
        role, who, org = requester["role"], requester["id"], requester["org"]
        kind = route(role, text, last_kind)
        self.traces.upsert(tid, tenant_id=who, text=text, status="running", org=org, requester_role=role, kind=kind,
                           conversation_id=cid)
        self.traces.touch(cid, last_kind=kind)
        self.traces.step(tid, "user", f"{role}_message", {"requester": requester, "text": text, "kind": kind,
                                                          "conversation_id": cid})
        self.traces.step(tid, "harness", "guards", config.guard_settings())
        snap = self.graph.get_state({"configurable": {"thread_id": cid}})
        history = list((snap.values or {}).get("messages") or [])
        state = {"thread_id": tid, "conversation_id": cid, "tenant_id": who, "role": role, "org": org, "kind": kind,
                 "messages": [*history, {"role": "user", "content": text}], "turn_start": len(history), "turns": 0,
                 "recent": [], "loop_warned": False, "tokens": 0, "active_s": 0.0, "halt": ""}
        reg = self.backend.call("POST", "/api/requests", token=self.token_for(state), key=f"{tid}:register",
                                body={"request_id": tid, "kind": kind, "requester_role": role, "requester_id": who})
        self.traces.step(tid, "harness", "register_request", {"status_code": reg[0], "body": reg[1]})
        items = self.open_items(state)
        state["context"] = context_text(items, len(history) and sum(m.get("role") == "user" for m in history) + 1)
        if items is not None:
            self.traces.step(tid, "harness", "context", {"work_orders": [o["id"] for o in items["work_orders"]],
                                                         "approvals": [a["id"] for a in items["approvals"]]})
        return self.drive(tid, state, cid)

    def resume(self, tid: str, decision: str) -> dict[str, Any]:
        th = self.traces.thread(tid)
        cid = (th or {}).get("conversation_id") or tid
        with self.lock(cid):
            th = self.traces.thread(tid)
            if not th or th["status"] != "waiting_approval":
                return {"thread_id": tid, "status": th["status"] if th else "unknown", "note": "not waiting"}
            out = self.drive(tid, Command(resume=decision), cid)
        if out["status"] != "waiting_approval" and th.get("conversation_id"):
            inbox = self.traces.take_inbox(cid)
            if inbox:  # what the requester said while the run was paused is the next turn
                requester = {"role": th.get("requester_role") or "tenant", "id": th["tenant_id"],
                             "org": th.get("org") or config.ORG}
                with self.lock(cid):
                    conv = self.traces.get_conversation(cid) or {}
                    self.turn(requester, cid, "\n".join(inbox), conv.get("last_kind"))
        return out

    def drive(self, tid: str, inp: Any, cid: str | None = None) -> dict[str, Any]:
        # recursion_limit: LangGraph's default (25 super-steps) is below the 27 that MAX_MODEL_TURNS model calls take,
        # so the turn limit could never be reached and a long request died with GraphRecursionError instead.
        cfg = {"configurable": {"thread_id": cid or tid}, "recursion_limit": 2 * config.MAX_MODEL_TURNS + 4}
        conv = {"conversation_id": cid} if cid else {}
        try:
            out = self.graph.invoke(inp, cfg)
        except Exception as e:  # the model or a node failed: the run stops, the requester gets a plain answer
            self.traces.step(tid, "error", type(e).__name__, {"detail": str(e)[:500]})
            reply = "系统暂时出错，已转给管家处理，我们会尽快联系您。"
            self.traces.upsert(tid, status="error", reply=reply)
            return {"thread_id": tid, **conv, "status": "error", "reply": reply}
        if out.get("__interrupt__"):
            aid = out["__interrupt__"][0].value["approval_id"]
            reply = f"您的报修需要管家审批（审批单 {aid}），审批后会第一时间通知您。"
            self.traces.upsert(tid, status="waiting_approval", reply=reply)
            return {"thread_id": tid, **conv, "status": "waiting_approval", "reply": reply, "approval_id": aid}
        last = out["messages"][-1]
        reply = last.get("content") or ""
        status = out.get("halt") or ("done" if not last.get("tool_calls") else "stopped")
        if out.get("halt"):
            reply = guards.HALT_REPLY[out["halt"]]
        self.traces.upsert(tid, status=status, reply=reply)
        self.traces.step(tid, "harness", "end", {"status": status})
        return {"thread_id": tid, **conv, "status": status, "reply": reply}


# ---- the service ----------------------------------------------------------------------------------------------
class ChatIn(BaseModel):
    tenant_id: str | None = None  # legacy: without a token, a tenant of the own org by id
    text: str = Field(min_length=1, max_length=500)
    conversation_id: str | None = None  # continue this conversation (default: the requester's current one)
    new_conversation: bool = False  # close the current conversation and start a new one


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
                "manager_token": config.MANAGER_TOKEN if config.LEGACY_TOKENS else None,
                "guards": config.guard_settings(), "guard_metrics": dict(agent.metrics)}

    @app.post("/api/chat")
    def chat(body: ChatIn, authorization: str = Header(default="")) -> dict[str, Any]:
        requester = who(authorization)
        if requester is None:
            if not (config.LEGACY_TOKENS and body.tenant_id):
                raise HTTPException(401, "a tenant or lead token is required")
            requester = {"role": "tenant", "id": body.tenant_id, "org": config.ORG}
        if requester["role"] not in ("tenant", "lead"):
            raise HTTPException(403, "only a tenant or a lead can start a request")
        return agent.start(requester, body.text, body.conversation_id, body.new_conversation)

    @app.get("/api/conversations/{cid}")
    def conversation(cid: str, authorization: str = Header(default="")) -> dict[str, Any]:
        conv = agent.traces.get_conversation(cid)
        viewer = who(authorization)
        if not conv or not visible({"org": conv["org"], "tenant_id": conv["requester_id"]}, viewer):
            raise HTTPException(404, "no such conversation")
        reqs = [t for t in agent.traces.threads(conv["requester_id"]) if t.get("conversation_id") == cid]
        return {**{k: v for k, v in conv.items() if k != "inbox"}, "held": len(json.loads(conv["inbox"] or "[]")),
                "requests": sorted(reqs, key=lambda t: t["created_at"])}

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
