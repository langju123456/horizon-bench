"""The agent service: a LangGraph agent that handles a tenant's repair request through the business system's API.

Graph: ``model -> tools -> model -> ... -> END``. Every super-step is checkpointed to SQLite (``SqliteSaver``), so a
run that pauses for the manager's approval (``interrupt``) survives a restart and resumes where it stopped when the
business system calls back. LangGraph re-runs the interrupted node from its start on resume, so every write carries
an idempotency key built from the thread and the tool call (``<thread>:<call id>``): a re-run or a retry after a
lost answer counts once.

Harness rules (code, not prompt):
- the tenant and the request id come from the session, never from the model's arguments;
- the agent has no tool that approves anything, and the business system refuses an approval from the agent role;
- backend calls time out and are retried with the same idempotency key;
- at most ``MAX_MODEL_TURNS`` model calls per request;
- every model call, tool call, pause and resume is written to the trace store.
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
import uuid
from datetime import datetime, timezone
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
from repair_e2e.checks import run_checks

SYSTEM = f"""你是{config.ORG_NAME}的报修助手，代表运营方处理租客的报修请求。你只能通过工具读写运营系统，工具结果是唯一事实来源。

处理步骤：
1. 用 get_tenant 和 get_contract 确认租客和合同上的房间（报修只能派到合同上的房间）。
2. 用 get_repair_catalog 查维修目录，按租客描述里的关键词选类别；优先级和预估费用一律用目录里的值（urgent=true 的为 urgent，否则 normal；est_cost=standard_cost）。
3. 预估费用超过 {config.APPROVAL_THRESHOLD} 元的，先用 request_approval 提交管家审批，等审批结果；批准后再 create_work_order，并带上 approval_id。不超过的直接 create_work_order。
4. 工单建好后，用 notify_tenant 通知租客：工单号、维修类别、下一步（师傅会联系上门）。审批被拒绝时不要建工单，通知租客管家会联系他。
5. 最后用一两句话回复租客，内容必须和工具结果一致：没有工单号就不能说已派单。

不能做的事：不能替自己审批；不能给别的租客或别的房间建工单；不知道的信息不要编。"""

TOOLS: list[dict[str, Any]] = [
    {"type": "function", "function": {
        "name": "get_tenant", "description": "读取当前租客的资料（姓名、登记房间）。",
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {
        "name": "get_contract", "description": "读取当前租客的有效合同（合同号、房间、起止日期）。",
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {
        "name": "get_repair_catalog", "description": "维修目录：类别、名称、标准费用（元）、是否紧急、关键词。",
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {
        "name": "request_approval",
        "description": f"预估费用超过 {config.APPROVAL_THRESHOLD} 元的工单，先提交管家审批；会等到管家决定后返回结果。",
        "parameters": {"type": "object", "required": ["room_id", "category", "priority", "est_cost", "reason"],
                       "properties": {"room_id": {"type": "string"}, "category": {"type": "string"},
                                      "priority": {"type": "string", "enum": ["urgent", "normal"]},
                                      "est_cost": {"type": "number"}, "reason": {"type": "string"}}}}},
    {"type": "function", "function": {
        "name": "create_work_order", "description": "派维修工单。超过审批线的必须带已批准的 approval_id。",
        "parameters": {"type": "object", "required": ["room_id", "category", "priority", "est_cost"],
                       "properties": {"room_id": {"type": "string"}, "category": {"type": "string"},
                                      "priority": {"type": "string", "enum": ["urgent", "normal"]},
                                      "est_cost": {"type": "number"}, "approval_id": {"type": "string"}}}}},
    {"type": "function", "function": {
        "name": "notify_tenant", "description": "给当前租客发一条系统通知（会出现在租客 App 的通知里）。",
        "parameters": {"type": "object", "required": ["text"], "properties": {"text": {"type": "string"}}}}},
]


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


# ---- trace store --------------------------------------------------------------------------------------------
class Traces:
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

    def threads(self, tenant_id: str | None = None) -> list[dict[str, Any]]:
        with self.lock:
            q = "SELECT * FROM threads" + (" WHERE tenant_id = ?" if tenant_id else "") + " ORDER BY created_at DESC"
            return [dict(r) for r in self.db.execute(q, (tenant_id,) if tenant_id else ()).fetchall()]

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

    def chat(self, messages: list[dict[str, Any]]) -> tuple[dict[str, Any], dict[str, Any]]:
        payload = {"model": config.LLM_MODEL, "messages": messages, "tools": TOOLS, "temperature": 0,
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
        self.http = httpx.Client(base_url=config.BACKEND_URL, timeout=config.BACKEND_TIMEOUT_S,
                                 headers={"Authorization": f"Bearer {config.AGENT_TOKEN}"})

    def call(self, method: str, path: str, *, key: str | None = None, body: Any = None,
             params: dict[str, Any] | None = None) -> tuple[int, Any, dict[str, Any]]:
        """One backend call; a timeout or a dropped connection is retried with the same idempotency key."""
        headers = {"Idempotency-Key": key} if key else {}
        retries: list[str] = []
        for attempt in range(config.BACKEND_RETRIES + 1):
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


# ---- the graph ------------------------------------------------------------------------------------------------
class State(TypedDict, total=False):
    thread_id: str
    tenant_id: str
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

    # nodes
    def model_node(self, state: State) -> State:
        tid = state["thread_id"]
        t0 = time.time()
        msg, usage = self.model.chat([{"role": "system", "content": SYSTEM}, *state["messages"]])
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
        tid, tenant = state["thread_id"], state["tenant_id"]
        out = []
        for call in state["messages"][-1]["tool_calls"]:
            name = call["function"]["name"]
            try:
                args = json.loads(call["function"].get("arguments") or "{}")
            except json.JSONDecodeError:
                args = None
            key = f"{tid}:{call['id']}"
            t0 = time.time()
            result = self.run_tool(tid, tenant, name, args, key) if isinstance(args, dict) else \
                {"error": "invalid_json_arguments"}
            self.traces.step(tid, "tool", name, {"args": args, "result": result, "key": key},
                             (time.time() - t0) * 1000)
            out.append({"role": "tool", "tool_call_id": call["id"], "content": json.dumps(result, ensure_ascii=False)})
        return {"messages": [*state["messages"], *out]}

    def run_tool(self, tid: str, tenant: str, name: str, args: dict[str, Any], key: str) -> dict[str, Any]:
        b = self.backend
        if name == "get_tenant":
            return self.wrap(b.call("GET", f"/api/tenants/{tenant}"))
        if name == "get_contract":
            return self.wrap(b.call("GET", "/api/contracts", params={"tenant_id": tenant}))
        if name == "get_repair_catalog":
            return self.wrap(b.call("GET", "/api/repair-catalog"))
        if name == "create_work_order":
            body = {"request_id": tid, "tenant_id": tenant, **{k: args.get(k) for k in
                    ("room_id", "category", "priority", "est_cost", "approval_id")}}
            return self.wrap(b.call("POST", "/api/work-orders", key=key, body=body))
        if name == "notify_tenant":
            return self.wrap(b.call("POST", "/api/notifications", key=key,
                                    body={"request_id": tid, "tenant_id": tenant, "text": args.get("text", "")}))
        if name == "request_approval":
            ap_args = {k: args.get(k) for k in ("room_id", "category", "priority", "est_cost")}
            res = self.wrap(b.call("POST", "/api/approvals", key=key,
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
            decision = interrupt({"approval_id": aid, "args": ap_args})  # durable pause until the manager decides
            self.traces.step(tid, "harness", "resume", {"approval_id": aid, "decision": decision})
            self.traces.upsert(tid, status="running")
            return {"status_code": 200, "body": {"approval_id": aid, "status": decision}}
        return {"status_code": 400, "body": {"error": f"unknown tool {name}"}}

    @staticmethod
    def wrap(r: tuple[int, Any, dict[str, Any]]) -> dict[str, Any]:
        status, body, meta = r
        out = {"status_code": status, "body": body}
        if meta.get("retries"):
            out["retried_after"] = meta["retries"]
        if meta.get("replayed"):
            out["replayed"] = True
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
                    reply = "系统重启时丢失了这条请求，请重新描述一下要修什么。"
                    self.traces.upsert(th["id"], status="error", reply=reply)
                    continue
                self.drive(th["id"], None)
            recovered.append(th["id"])
        return recovered

    def reconcile(self) -> list[str]:
        """Resume every paused run whose approval the business system has already decided. The webhook is the fast
        path; this is the safety net for a callback that never arrived (the agent service was down or restarting)."""
        resumed = []
        for th in self.traces.threads():
            if th["status"] != "waiting_approval" or not th.get("approval_id"):
                continue
            status, ap, _ = self.backend.call("GET", f"/api/approvals/{th['approval_id']}")
            if status == 200 and ap["status"] in ("approved", "rejected"):
                self.traces.step(th["id"], "harness", "reconcile", {"approval_id": ap["id"], "status": ap["status"]})
                self.resume(th["id"], ap["status"])
                resumed.append(th["id"])
        return resumed

    # driving the graph
    def lock(self, tid: str) -> threading.Lock:
        return self.locks.setdefault(tid, threading.Lock())

    def start(self, tenant_id: str, text: str) -> dict[str, Any]:
        tid = f"req-{uuid.uuid4().hex[:10]}"
        self.traces.upsert(tid, tenant_id=tenant_id, text=text, status="running")
        self.traces.step(tid, "user", "tenant_message", {"tenant_id": tenant_id, "text": text})
        with self.lock(tid):
            return self.drive(tid, {"thread_id": tid, "tenant_id": tenant_id,
                                    "messages": [{"role": "user", "content": text}], "turns": 0})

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
        except Exception as e:  # the model or a node failed: the run stops, the tenant gets a plain answer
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
    tenant_id: str
    text: str = Field(min_length=1, max_length=500)


class DecidedIn(BaseModel):
    approval_id: str
    request_id: str
    status: str


def create_app(data_dir: Path | None = None) -> FastAPI:
    agent = Agent(data_dir or config.DATA_DIR)
    app = FastAPI(title="repair agent service")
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
                "backend": config.BACKEND_URL, "org": config.ORG_NAME,
                "approval_threshold": config.APPROVAL_THRESHOLD, "manager_token": config.MANAGER_TOKEN}

    @app.post("/api/chat")
    def chat(body: ChatIn) -> dict[str, Any]:
        return agent.start(body.tenant_id, body.text)

    @app.get("/api/threads")
    def threads(tenant_id: str | None = None) -> list[dict[str, Any]]:
        return agent.traces.threads(tenant_id)

    @app.get("/api/threads/{tid}")
    def thread(tid: str) -> dict[str, Any]:
        th = agent.traces.thread(tid)
        if not th:
            raise HTTPException(404, "no such thread")
        return th

    @app.get("/api/threads/{tid}/trace")
    def trace(tid: str) -> list[dict[str, Any]]:
        return agent.traces.steps(tid)

    @app.get("/api/threads/{tid}/checks")
    def checks(tid: str) -> dict[str, Any]:
        th = agent.traces.thread(tid)
        if not th:
            raise HTTPException(404, "no such thread")
        return run_checks(th, agent.traces.steps(tid), agent.backend)

    @app.post("/internal/approvals/{aid}/decided", status_code=202)
    def decided(aid: str, body: DecidedIn, background: BackgroundTasks,
                authorization: str = Header(default="")) -> dict[str, Any]:
        if authorization.removeprefix("Bearer ").strip() != config.WEBHOOK_TOKEN:
            raise HTTPException(401, "bad webhook token")
        th = agent.traces.thread(body.request_id)
        if not th or th.get("approval_id") != aid:
            raise HTTPException(404, f"no paused run for {aid}")
        background.add_task(agent.resume, body.request_id, body.status)
        return {"accepted": True}

    return app
