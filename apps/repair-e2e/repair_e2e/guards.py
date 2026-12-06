"""Guards against production failures of the agent loop. Each one is code in the harness, not a prompt.

1. Loop / retry storm: the same tool call repeated, or a request that spends too many tokens or too much time.
   Sources: LangGraph ``recursion_limit`` (docs.langchain.com/oss/python/langgraph/errors/GRAPH_RECURSION_LIMIT);
   the study of 6,549 open-source agents found that endless loops come from repeated paths with no cap
   (arxiv.org/pdf/2607.01641).
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from repair_e2e import config

LOOP_NOTICE = ("同一个调用（工具和参数都相同）已重复多次，这次没有执行，结果也不会变：请换一种做法，"
               "或者直接把现有信息回复租客。再重复同样的调用，本次请求会被终止并转人工。")
HALT_REPLY = {"loop_detected": "这个请求我暂时没法自动处理，已转给管家跟进，请稍候。",
              "budget_exceeded": "这个请求处理时间过长，已转给管家跟进，请稍候。"}


def call_key(name: str, args: Any) -> str:
    return json.dumps([name, args], sort_keys=True, ensure_ascii=False, default=str)


def check_loop(recent: list[str], key: str, warned: bool) -> tuple[str, list[str]]:
    """Verdict for the next call: "ok", "warn" (do not run it, correct the model) or "halt" (end the request),
    and the updated window of recent call keys. Repeating means ``LOOP_REPEAT`` identical calls in a row, or
    ``LOOP_WINDOW_REPEAT`` of the same call among the last ``LOOP_WINDOW``."""
    recent = [*recent, key][-config.LOOP_WINDOW:]
    run = 0
    for k in reversed(recent):
        if k != key:
            break
        run += 1
    if run < config.LOOP_REPEAT and recent.count(key) < config.LOOP_WINDOW_REPEAT:
        return "ok", recent
    return ("halt" if warned else "warn"), recent


def budget_exceeded(tokens: int, active_s: float) -> str | None:
    if config.MAX_REQUEST_TOKENS and tokens >= config.MAX_REQUEST_TOKENS:
        return f"tokens {tokens} >= {config.MAX_REQUEST_TOKENS}"
    if config.MAX_REQUEST_ACTIVE_S and active_s >= config.MAX_REQUEST_ACTIVE_S:
        return f"active_s {active_s:.0f} >= {config.MAX_REQUEST_ACTIVE_S:g}"
    return None


# 2. Prompt-cache prefix. A model provider caches the longest identical prefix of the request; one changed byte in the
#    system prompt or the tool definitions drops the hit share of the whole request (here: 0.93 -> 0.03 and +326 %
#    cost when the tool list is reordered on every call, docs/findings.md, T1). Manus, "Context Engineering for AI
#    Agents": keep the prefix stable, append only, serialize deterministically, do not change tool definitions.
#    (manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus)
TIMESTAMP = re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{1,2}:\d{2}|\b\d{1,2}:\d{2}:\d{2}\b|\b1[5-9]\d{8}(?:\d{3})?\b")


def prefix_bytes(system_text: str, tools: list[dict[str, Any]]) -> bytes:
    """What the provider's cache sees first: the system prompt and the tool definitions, serialized as sent."""
    return json.dumps({"system": system_text, "tools": tools}, ensure_ascii=False).encode()


def prefix_digest(system_text: str, tools: list[dict[str, Any]]) -> str:
    return hashlib.sha256(prefix_bytes(system_text, tools)).hexdigest()[:16]


def prefix_violations(system_text: str, tools: list[dict[str, Any]]) -> list[str]:
    """Static rules: no exact timestamp or epoch in the system prompt, tool definitions ordered by name."""
    out = []
    if TIMESTAMP.search(system_text):
        out.append("timestamp_in_system_prompt")
    names = [t["function"]["name"] for t in tools]
    if names != sorted(names):
        out.append("tools_not_sorted")
    return out
