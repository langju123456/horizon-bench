"""Context compaction modes of the LLM agent (``LLMConfig.compaction``), and the pieces the event log needs to
rebuild what they sent.

* ``window`` (default): keep the system prompt and the last N messages; the dropped part becomes a deterministic
  digest saved to a note, as a real ``write_note`` step.
* ``micro``: drop nothing. Older tool results are replaced by a one-line placeholder that says which step and tool
  they came from; the newest K keep their text. Every tool message stays right after the assistant message that
  called it, so the sequence stays valid for the API. Takes no step. If the context is still over budget, the
  agent falls back to ``window``.
* ``summary``: one extra model call turns the dropped part into a ``ContextSummary``; it replaces the dropped
  messages and is saved to the note (a real step, whose record carries that call's tokens and cost). An invalid or
  failed summary falls back to ``window`` and the record says why.

A compaction is part of one step, and a step's events, record and checkpoint commit in one transaction (see
``Store.save_step``). A process killed in the middle of a compaction therefore leaves nothing behind, and the
resumed run compacts again from the checkpoint before it: no start/end markers are needed to detect a half-done one.
"""

from __future__ import annotations

import json
import re
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

PLACEHOLDER = "[step {step} {tool} result omitted to fit the context; call the tool again if you need it]"
PLACEHOLDER_MARK = "result omitted to fit the context"
SUMMARY_MAX_TOKENS = 1024

SUMMARY_SYSTEM = (
    "You compress the earlier part of an operator's conversation so the operator can continue without it. "
    "Return only one JSON object, no prose, with these keys:\n"
    "settings: object, each control the operator set -> the value still in force\n"
    "open_problems: list of {\"what\": text, \"since_step\": integer or null}, problems still going on\n"
    "unacknowledged_alarms: list of text, alarms raised and not yet acknowledged\n"
    "events_seen: list of {\"what\": text, \"step\": integer or null}, every disturbance or event observed, with "
    "its step, as the final report will need them\n"
    "notes_written: list of note keys saved so far\n"
    "Use only facts in the transcript. Keep step numbers exact.")


class Since(BaseModel):
    what: str
    since_step: int | None = None


class Seen(BaseModel):
    what: str
    step: int | None = None


class ContextSummary(BaseModel):
    """The fields a summary must have; a reply that does not validate is not used."""

    model_config = ConfigDict(extra="ignore")
    settings: dict[str, Any] = Field(default_factory=dict)
    open_problems: list[Since] = Field(default_factory=list)
    unacknowledged_alarms: list[str] = Field(default_factory=list)
    events_seen: list[Seen] = Field(default_factory=list)
    notes_written: list[str] = Field(default_factory=list)


def transcript(dropped: list[dict[str, Any]]) -> str:
    """The dropped messages as plain lines, deterministic, so the summary request can be rebuilt from the log."""
    lines = []
    for m in dropped:
        if m["role"] == "assistant":
            calls = [f"{c['function']['name']}({c['function']['arguments']})" for c in m.get("tool_calls") or []]
            text = (m.get("content") or "").strip()
            lines.append("operator: " + "; ".join(([text] if text else []) + calls))
        elif m["role"] == "tool":
            lines.append(f"{m.get('name', 'tool')} -> {m['content']}")
        else:
            lines.append(f"{m['role']}: {m['content']}")
    return "\n".join(lines)


def summary_payload(messages: list[dict[str, Any]], cut: int, params: dict[str, Any]) -> dict[str, Any]:
    """The summary request for the messages a trim at ``cut`` would drop (all but the system prompt)."""
    return {**params, "messages": [{"role": "system", "content": SUMMARY_SYSTEM},
                                   {"role": "user", "content": transcript(messages[1:cut])}]}


def parse_summary(text: str) -> ContextSummary:
    """The first JSON object in a reply, validated. Raises ValueError when there is none or it does not fit."""
    match = re.search(r"\{.*\}", text, flags=re.S)
    if not match:
        raise ValueError("no JSON object in the summary reply")
    return ContextSummary.model_validate(json.loads(match.group(0)))


def tool_step(content: str) -> str:
    """The step a tool message reports ({"step": n, "result": ...}), for the placeholder."""
    try:
        return str(json.loads(content.split("\n", 1)[0])["step"])
    except (ValueError, KeyError, TypeError):
        return "?"
