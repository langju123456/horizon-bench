"""Session event log: every change to what the model sees, so that any request can be rebuilt exactly.

The checkpoint holds the agent's *current* conversation, which the rolling window and session resets keep
rewriting; after a run, the conversation that produced step 57's decision is gone. This log keeps it. The agent
records each change to its conversation as an event; the runner commits the events of a step in the same SQLite
transaction as the step record and the checkpoint (``Store.save_step``), so anything the model was shown is on
disk before the step counts as done, and a resumed run neither repeats nor skips an event.

Event kinds, in order within a run:

``tools``   ``{"tools": [...]}``                     the tool schemas, once, before the first request
``reset``   ``{"messages": [...]}``                  a session starts: the conversation is replaced
``append``  ``{"message": {...}}``                   one message added at the end
``trim``    ``{"keep_from": i, "note": {...}}``      the rolling window: ``[messages[0], note, *messages[i:]]``
``request`` ``{"sha256": h, "params": {...}}``       a request was sent; ``params`` is the payload without
                                                      ``messages`` and ``tools``; ``h`` hashes the whole payload

``rebuild`` replays the events and, at each request, reassembles the payload and hashes it again. A match proves
the log is complete: the reassembled request is byte-for-byte (in canonical JSON) the one that was sent.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any


def canonical(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def payload_sha256(payload: dict[str, Any]) -> str:
    return hashlib.sha256(canonical(payload).encode()).hexdigest()


@dataclass
class Rebuilt:
    step: int
    payload: dict[str, Any]
    recorded_sha256: str
    rebuilt_sha256: str

    @property
    def ok(self) -> bool:
        return self.recorded_sha256 == self.rebuilt_sha256


def rebuild(events: list[tuple[int, dict[str, Any]]]) -> list[Rebuilt]:
    """Every request in ``events`` (as returned by ``Store.events``), reassembled from the events before it."""
    messages: list[dict[str, Any]] = []
    tools: list[dict[str, Any]] = []
    out: list[Rebuilt] = []
    for step, e in events:
        kind = e["kind"]
        if kind == "tools":
            tools = e["tools"]
        elif kind == "reset":
            messages = list(e["messages"])
        elif kind == "append":
            messages.append(e["message"])
        elif kind == "trim":
            messages = [messages[0], e["note"], *messages[e["keep_from"]:]]
        elif kind == "request":
            payload = {**e["params"], "messages": messages, "tools": tools}
            out.append(Rebuilt(step, json.loads(canonical(payload)), e["sha256"], payload_sha256(payload)))
        else:
            raise ValueError(f"unknown event kind {kind!r}")
    return out
