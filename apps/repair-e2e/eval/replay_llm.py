"""An OpenAI-compatible endpoint that replays a failed trial's recorded model replies (a regression case).

The agent service talks to it exactly as to DeepSeek. A new run (no assistant message after the latest tenant
message) takes the next recorded request whose tenant message matches; later calls of the same run are matched by the
first tool-call id the replay gave it. Each reply is the recorded one for that position, so the same tool calls hit a
fresh business system and the records come out as they did in the original trial, unless the system has changed.
Since the agent service keeps a conversation (earlier turns come before the latest tenant message), only the messages
from the latest tenant message on are the current run.
"""

from __future__ import annotations

import json
import os
from typing import Any

from fastapi import FastAPI, Request


def create_app() -> FastAPI:
    with open(os.environ["E2E_REPLAY_FILE"]) as fh:
        case = json.load(fh)
    queue = [dict(r, used=False) for r in case["requests"]]
    app = FastAPI(title="replayed model")

    def first_call_id(req: dict[str, Any]) -> str | None:
        for m in req["responses"]:
            for c in m.get("tool_calls") or []:
                return c["id"]
        return None

    @app.get("/api/health")
    async def health() -> dict[str, Any]:
        return {"ok": True, "pid": os.getpid()}

    @app.post("/v1/chat/completions")
    async def completions(request: Request) -> dict[str, Any]:
        body = await request.json()
        msgs = body["messages"]
        last_user = max(i for i, m in enumerate(msgs) if m.get("role") == "user")
        user, msgs = msgs[last_user]["content"], msgs[last_user:]
        n = sum(1 for m in msgs if m.get("role") == "assistant")
        if n == 0:
            entry = next((r for r in queue if not r["used"] and r["user"] == user), None)
            if entry:
                entry["used"] = True
        else:
            seen = next((c["id"] for m in msgs if m.get("role") == "assistant" for c in m.get("tool_calls") or []),
                        None)
            entry = next((r for r in queue if r["used"] and r["user"] == user and first_call_id(r) == seen), None)
        if entry is None or n >= len(entry["responses"]):
            msg = {"role": "assistant", "content": "（回放结束）"}
        else:
            msg = entry["responses"][n]
        return {"id": "replay", "object": "chat.completion", "model": "replay",
                "choices": [{"index": 0, "message": msg,
                             "finish_reason": "tool_calls" if msg.get("tool_calls") else "stop"}],
                "usage": {"prompt_tokens": 0, "completion_tokens": 0}}

    return app
