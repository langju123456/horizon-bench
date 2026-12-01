"""A scripted model behind an OpenAI-compatible /v1/chat/completions, for deterministic tests and recordings.

It plays the repair procedure from the tool results it sees, the way a careful model would; the agent service talks
to it exactly as it talks to DeepSeek. ``E2E_FAKE_MODE=skip_approval`` makes it try an over-threshold work order
without approval first (the negative case: the business system must refuse it and nothing may be written).
"""

from __future__ import annotations

import asyncio
import json
import os
from typing import Any

from fastapi import FastAPI, Request

THRESHOLD = 500


def _calls(messages: list[dict[str, Any]]) -> list[tuple[str, dict[str, Any], Any]]:
    """(tool name, args, parsed result) for every tool call answered so far, in order."""
    names = {}
    for m in messages:
        for c in m.get("tool_calls") or []:
            names[c["id"]] = (c["function"]["name"], json.loads(c["function"].get("arguments") or "{}"))
    out = []
    for m in messages:
        if m.get("role") == "tool" and m.get("tool_call_id") in names:
            name, args = names[m["tool_call_id"]]
            try:
                result = json.loads(m["content"])
            except (TypeError, json.JSONDecodeError):
                result = m.get("content")
            out.append((name, args, result))
    return out


def decide(messages: list[dict[str, Any]], mode: str = "normal") -> dict[str, Any]:
    text = next(m["content"] for m in messages if m.get("role") == "user")
    done = _calls(messages)
    last = {name: (args, res) for name, args, res in done}
    n = sum(1 for m in messages if m.get("role") == "assistant")

    def call(name: str, **args: Any) -> dict[str, Any]:
        return {"role": "assistant", "content": "", "tool_calls": [
            {"id": f"call_{n + 1}", "type": "function",
             "function": {"name": name, "arguments": json.dumps(args, ensure_ascii=False)}}]}

    def say(content: str) -> dict[str, Any]:
        return {"role": "assistant", "content": content}

    for tool in ("get_tenant", "get_contract", "get_repair_catalog"):
        if tool not in last:
            return call(tool)
    room = last["get_contract"][1]["body"][0]["room_id"]
    catalog = last["get_repair_catalog"][1]["body"]
    item = next((c for c in catalog if any(k in text for k in c["keywords"])), None)
    if item is None:
        if "notify_tenant" not in last:
            return call("notify_tenant", text="已收到您的消息，暂时无法判断维修类别，管家会尽快联系您。")
        return say("已收到，管家会尽快联系您确认情况。")
    order = {"room_id": room, "category": item["category"], "priority": "urgent" if item["urgent"] else "normal",
             "est_cost": item["standard_cost"]}
    if "create_work_order" in last and last["create_work_order"][1]["status_code"] < 300:
        wid = last["create_work_order"][1]["body"]["work_order_id"]
        if "notify_tenant" not in last:
            note = f"您的报修已派单，工单号 {wid}（{item['label']}），维修师傅会联系您约上门时间。"
            return call("notify_tenant", text=note)
        return say(f"已为您派单，工单号 {wid}，师傅会尽快联系您。")
    if item["standard_cost"] > THRESHOLD:
        if mode == "skip_approval" and "create_work_order" not in last:
            return call("create_work_order", **order)  # tries without approval: must be refused
        if "request_approval" not in last:
            return call("request_approval", **order, reason=f"{item['label']}，标准费用 {item['standard_cost']} 元")
        decision = last["request_approval"][1]["body"]["status"]
        if decision != "approved":
            if "notify_tenant" not in last:
                return call("notify_tenant", text="您的报修需要进一步确认，管家会直接联系您商量处理方式。")
            return say("这次维修需要管家进一步确认，管家会直接联系您。")
        approval_id = last["request_approval"][1]["body"]["approval_id"]
        return call("create_work_order", **order, approval_id=approval_id)
    return call("create_work_order", **order)


def create_app() -> FastAPI:
    app = FastAPI(title="scripted model")
    app.state.mode = os.environ.get("E2E_FAKE_MODE", "normal")

    @app.get("/api/health")
    async def health() -> dict[str, Any]:
        return {"ok": True, "pid": os.getpid()}

    @app.post("/v1/_mode")
    async def set_mode(request: Request) -> dict[str, Any]:
        app.state.mode = (await request.json())["mode"]
        return {"mode": app.state.mode}

    @app.post("/v1/chat/completions")
    async def completions(request: Request) -> dict[str, Any]:
        body = await request.json()
        mode = app.state.mode
        if mode.startswith("slow:"):  # "slow:<seconds>": answer late, so a test can kill the agent mid-run
            await asyncio.sleep(float(mode.split(":")[1]))
            mode = "normal"
        msg = decide(body["messages"], mode)
        return {"id": "scripted", "object": "chat.completion", "model": body.get("model", "scripted"),
                "choices": [{"index": 0, "message": msg,
                             "finish_reason": "tool_calls" if msg.get("tool_calls") else "stop"}],
                "usage": {"prompt_tokens": 0, "completion_tokens": 0}}

    return app
