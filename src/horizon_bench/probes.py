"""Cache probes (``LLMConfig.cache_probe``, T1): deliberate request changes that measure what breaks a provider's
prefix cache. Each probe changes only the request sent to the model, never the conversation the agent keeps, the
tool results or the trace; and each one is logged with the request, so the event log still rebuilds it exactly.

* ``ts-prefix``: the current time (UTC, to the second) as the first line of the system prompt
* ``ts-suffix``: the same line appended to the last message
* ``tool-shuffle``: the tool list in an order drawn from (run id, call number), so a replay draws the same order
"""

from __future__ import annotations

import random
import time
from typing import Any, Literal

Probe = Literal["none", "ts-prefix", "ts-suffix", "tool-shuffle"]


def draw(probe: Probe, tools: list[dict[str, Any]], key: str) -> dict[str, Any] | None:
    """What this call's probe inserts, as logged in its request event (None when off)."""
    if probe == "none":
        return None
    if probe in ("ts-prefix", "ts-suffix"):
        return {"kind": probe, "text": "Current time: " + time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime())}
    order = [t["function"]["name"] for t in tools]
    random.Random(key).shuffle(order)
    return {"kind": "tool-shuffle", "order": order}


def apply(probe: dict[str, Any] | None, messages: list[dict[str, Any]],
          tools: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """The messages and tools actually sent; the inputs are not modified."""
    if probe is None:
        return messages, tools
    if probe["kind"] == "ts-prefix":
        first = {**messages[0], "content": probe["text"] + "\n\n" + messages[0]["content"]}
        return [first, *messages[1:]], tools
    if probe["kind"] == "ts-suffix":
        last = {**messages[-1], "content": (messages[-1].get("content") or "") + "\n\n" + probe["text"]}
        return [*messages[:-1], last], tools
    by_name = {t["function"]["name"]: t for t in tools}
    return messages, [by_name[n] for n in probe["order"]]
