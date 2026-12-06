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


# 3. Tool result length. A long observation is paid for on every later model call and pushes the useful part out of the
#    model's attention. Anthropic, "Writing effective tools for agents": paginate, filter, truncate with sensible
#    defaults, offer a concise / detailed response_format, and tell the model how to fetch more when a result is cut.
#    (anthropic.com/engineering/writing-tools-for-agents)
CONCISE: dict[str, tuple[str, ...]] = {
    "get_repair_catalog": ("category", "label", "standard_cost", "urgent"),
    "get_bills": ("id", "month", "total", "status", "late_fee", "late_days"),
    "list_vacant_rooms": ("id", "building", "number", "rent"),
    "get_my_open_items": ("id", "category", "status", "priority", "est_cost"),
}
PAGED = tuple(CONCISE)  # tools whose definition has limit / offset / response_format
PAGE_PROPS = {"limit": {"type": "integer", "description": "最多返回多少条（默认全部；过长会被截断并提示翻页）"},
              "offset": {"type": "integer", "description": "从第几条开始（0 起），用于翻页"},
              "response_format": {"type": "string", "enum": ["concise", "detailed"],
                                  "description": "concise 只返回关键字段，detailed（默认）返回全部字段"}}


def _main_list(body: Any) -> tuple[list[Any], str | None] | None:
    """The list a result is mostly made of: the body itself, or its longest list field."""
    if isinstance(body, list):
        return body, None
    if isinstance(body, dict):
        lists = [(k, v) for k, v in body.items() if isinstance(v, list)]
        if lists:
            k, v = max(lists, key=lambda kv: _size(kv[1]))
            return v, k
    return None


def _size(x: Any) -> int:
    return len(json.dumps(x, ensure_ascii=False))


def _int(x: Any, default: int) -> int:
    return x if isinstance(x, int) and not isinstance(x, bool) and x >= 0 else default


def shape_observation(name: str, args: dict[str, Any], result: dict[str, Any],
                      max_chars: int | None = None) -> dict[str, Any]:
    """Apply the tool's own paging arguments, then cut what still exceeds ``max_chars`` at a whole item. A result
    that fits and was not paged comes back unchanged, so short observations are byte-for-byte what they were."""
    max_chars = max_chars or config.OBS_MAX_CHARS
    body = result.get("body")
    found = _main_list(body)
    paged = any(args.get(k) is not None for k in ("limit", "offset", "response_format")) and name in PAGED
    if found is None or result.get("status_code") != 200:
        if _size(result) <= max_chars:
            return result
        text = json.dumps(body, ensure_ascii=False)
        return {**result, "body": {"truncated": True, "chars_total": len(text), "chars_shown": max_chars,
                                   "text": text[:max_chars], "hint": "结果太长已截断；换一个更具体的查询。"}}
    items, field = found
    total = len(items)
    if args.get("response_format") == "concise" and name in CONCISE:
        items = [{k: it.get(k) for k in CONCISE[name] if k in it} if isinstance(it, dict) else it for it in items]
    offset = _int(args.get("offset"), 0) if name in PAGED else 0
    end = min(total, offset + _int(args.get("limit"), total)) if name in PAGED else total

    def build(upto: int) -> dict[str, Any]:
        page = {"offset": offset, "returned": upto - offset, "total": total}
        if upto < total:
            page["next_offset"] = upto
            page["hint"] = (f"还有 {total - upto} 条没有显示；用 offset={upto} 再调用 {name} 取下一页"
                            + ("，也可以加 response_format=concise 只取关键字段。" if name in PAGED
                               else "；该工具不支持翻页，请换更具体的查询。"))
        shown = items[offset:upto]
        out = ({**body, field: shown} if field else {"items": shown})
        return {**result, "body": {**out, "page": page}}

    if not paged and _size(result) <= max_chars:
        return result
    lo, hi = offset + 1, max(end, offset + 1)  # the largest page that fits (at least one item)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        lo, hi = (mid, hi) if _size(build(mid)) <= max_chars else (lo, mid - 1)
    upto = lo
    return build(upto)


# 4. Few-shot drift. In a long run of similar items the history is full of the same shape (same tool-result layout, same
#    wording of the replies), and the model copies the shape instead of reading the new item. Manus, "Don't get
#    few-shotted": add a small amount of structured variation in serialization templates, wording and order.
#    Off by default (config.VARIATION); same meaning, deterministic in the turn number so a run replays identically.
RECORDS_LEAD = ("这位租客当前在业务系统里的工单和审批（本轮开始时读取，以此为准）：",
                "业务系统里这位租客现有的工单和审批（本轮开始时的读数，以此为准）：",
                "本轮开始时从业务系统读到的这位租客的工单和审批（以此为准）：")


def vary(value: Any, turn: int) -> Any:
    """The same JSON value with every object's keys rotated by an amount that depends on the turn number. Equal to
    the input as data; different as text from one turn to the next."""
    if isinstance(value, dict):
        items = [(k, vary(v, turn)) for k, v in value.items()]
        shift = turn % len(items) if items else 0
        return dict(items[shift:] + items[:shift])
    if isinstance(value, list):
        return [vary(v, turn) for v in value]
    return value
