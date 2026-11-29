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
``request`` may also carry ``"probe"``: the cache probe applied to that one request (``probes.apply``)
``replace`` ``{"at": [[i, content], ...]}``          micro-compaction: message i's content replaced in place
``summary_request`` ``{"cut": i, "sha256": h, "params": {...}}``  a summary of ``messages[1:i]`` was asked for;
                                                      the payload is ``compaction.summary_payload``

``rebuild`` replays the events and, at each request, reassembles the payload and hashes it again. A match proves
the log is complete: the reassembled request is byte-for-byte (in canonical JSON) the one that was sent.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any

from horizon_bench.compaction import summary_payload
from horizon_bench.probes import apply as apply_probe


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
    kind: str = "conversation"  # or "summary": the extra call of summary compaction

    @property
    def ok(self) -> bool:
        return self.recorded_sha256 == self.rebuilt_sha256


def rebuild(events: list[tuple[int, dict[str, Any]]]) -> list[Rebuilt]:
    """Every request in ``events`` (as returned by ``Store.events``), reassembled from the events before it.
    Events tagged with a ``role`` (two agents in one run, agents/multi.py) are separate conversations: each role's
    events are replayed on their own and the requests merged in step order."""
    roles = list(dict.fromkeys(e.get("role") for _, e in events))
    if roles != [None]:
        merged = [r for role in roles for r in _rebuild_one([(s, e) for s, e in events if e.get("role") == role])]
        return sorted(merged, key=lambda r: r.step)
    return _rebuild_one(events)


def _rebuild_one(events: list[tuple[int, dict[str, Any]]]) -> list[Rebuilt]:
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
        elif kind == "replace":
            for i, content in e["at"]:
                messages[i] = {**messages[i], "content": content}
        elif kind == "request":
            sent_messages, sent_tools = apply_probe(e.get("probe"), messages, tools)
            payload = {**e["params"], "messages": sent_messages, "tools": sent_tools}
            out.append(Rebuilt(step, json.loads(canonical(payload)), e["sha256"], payload_sha256(payload)))
        elif kind == "summary_request":
            payload = summary_payload(messages, e["cut"], e["params"])
            out.append(Rebuilt(step, json.loads(canonical(payload)), e["sha256"], payload_sha256(payload),
                               "summary"))
        else:
            raise ValueError(f"unknown event kind {kind!r}")
    return out
