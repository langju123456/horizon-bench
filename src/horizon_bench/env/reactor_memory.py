"""T17 report memory: five ways for the harness to help the agent remember what happened in its shift.

The failure they target (T11 data): almost every event missing from a shift report had its alarm in a tool result
the agent received; it saw the evidence and did not write it down or look it up. Each way is an opt-in variant:

* ``mem_notes``  structured note-taking: ``record_event`` / ``list_events``, kept by the harness across resets
  (Anthropic's context-engineering post: notes written outside the context window and read back later);
* ``mem_search`` retrieval over the agent's own history: every tool result of the shift is kept, and
  ``search_history`` finds the ones that contain a word (an alarm code, a sensor name);
* ``mem_check``  query decomposition at report time: the first ``finish`` is held back once and the agent is told
  to check the four event types one by one;
* ``mem_cite``   citation and verification: each reported event names ``evidence_step``, the step whose tool result
  showed it; the harness checks that result and sends the report back (at most twice) when it does not;
* ``mem_ledger`` the harness keeps the ledger itself, from the alarms the agent has seen, and shows it: the
  upper reference, the same move as T10's code control loop.

Round two (after round one: the ledger won, and 11 of its 12 remaining misses were entries the agent had been
shown and did not copy). Both keep the ledger and follow OpenAI's evidence-review cookbook: facts that reach the
output come from a record with stable ids, and a program checks them.

* ``mem_complete`` completeness check: each event may name ``alarm_id``; a finish whose events leave a ledger alarm
  uncited is sent back (at most twice) with the missing entries listed;
* ``mem_autofill`` the harness adds every ledger entry the report does not already cover to its events; the agent
  writes the rest. The output's facts come from the system of record, not from the model copying them.

Only what the agent itself received goes into the history and the ledger, never the true state. Holding a finish
back takes one step and happens only when a step is left after it.
"""

from __future__ import annotations

import json
from typing import Any

from pydantic import Field

from horizon_bench.tools import Args, ToolOutcome, tool

MEMORY_VARIANTS = ("mem_notes", "mem_search", "mem_check", "mem_cite", "mem_ledger", "mem_complete", "mem_autofill")
LEDGER_VARIANTS = ("mem_ledger", "mem_complete", "mem_autofill")
HISTORY_VARIANTS = ("mem_search", "mem_cite", *LEDGER_VARIANTS)
FINISH_VARIANTS = ("mem_check", "mem_cite", "mem_complete", "mem_autofill")  # these read or change the finish
AUTOFILL_NEAR = 5  # a reported event of the ledger entry's type this close to its step already covers it
EVENT_TYPES = ("feed_change", "sensor_drift", "sensor_dropout", "valve_stuck")
# what in a tool result shows each event: its alarm code, or the message the tool itself returns
EVIDENCE = {
    "feed_change": ("FEED_COMPOSITION",),
    "sensor_dropout": ("TT101_COMM_FAULT", "TT-101 comm fault"),
    "valve_stuck": ("CV301_TRAVEL_DEVIATION", "travel deviation"),
    "sensor_drift": ("TT101_DEVIATION",),
}
ALARM_TYPE = {"FEED_COMPOSITION": "feed_change", "TT101_COMM_FAULT": "sensor_dropout",
              "CV301_TRAVEL_DEVIATION": "valve_stuck", "TT101_DEVIATION": "sensor_drift"}
SEARCH_LIMIT, RESULT_CHARS, MAX_RECORDED, CITE_RETRIES = 8, 300, 40, 2
# the plant's own tools: only what these returned counts as history and as evidence (not the agent's notes)
ENV_TOOLS = ("read_sensor", "set_coolant", "set_feed", "get_alarms", "ack_alarm")

MEMORY_NOTES = {
    "mem_notes": "When a tool result shows a reportable event (an alarm about it, a sensor fault, a valve that does "
                 "not move), record it at once with record_event; list_events shows what you recorded, and the "
                 "harness keeps it across session resets.",
    "mem_search": "search_history(query) searches every tool result you have received this shift, for example "
                  "an alarm code or a sensor name, and returns the matching steps.",
    "mem_cite": "Every event in your final report must give evidence_step: the step whose tool result showed the "
                "event. The harness checks that result and sends the report back if it does not show the event.",
    "mem_complete": "Every entry of the EVENT LEDGER must be in your final report as an event that gives its alarm_id "
                    "(the alarm's id). The harness checks this and sends the report back if one is missing.",
    "mem_autofill": "The harness adds every EVENT LEDGER entry to the events of your final report itself; list any "
                    "other event you saw.",
}
CHECK_NOTE = ("NOT SUBMITTED YET (report check). Before finishing, go through the event types one by one: "
              "feed_change, sensor_dropout, valve_stuck, sensor_drift. For each, check your notes and what you saw "
              "this shift for its evidence (its alarm, the tool's own error), and list it with the step it started "
              "if it happened. Then call finish again.")


class RecordEventArgs(Args):
    type: str = Field(description="feed_change, sensor_drift, sensor_dropout or valve_stuck")
    step: int = Field(ge=0, description="step at which the event started (approximate)")
    evidence: str = Field(default="", max_length=200, description="what showed it, e.g. the alarm id and code")


class SearchArgs(Args):
    query: str = Field(min_length=1, max_length=80)


def _text(x: Any) -> str:
    return x if isinstance(x, str) else json.dumps(x, ensure_ascii=False, sort_keys=True)


def shows(event_type: str, text: str) -> bool:
    return any(k in text for k in EVIDENCE.get(event_type, ()))


class ReportMemory:
    """Mixed into ReactorToolBox; every method is a no-op unless one of MEMORY_VARIANTS is on."""

    options: frozenset[str]
    env: Any

    def _mem_init(self) -> None:
        self.history: list[dict[str, Any]] = []  # every tool result the agent received: step, tool, args, text
        self.recorded: list[dict[str, Any]] = []
        self.ledger: list[dict[str, Any]] = []
        self.mem_flags: dict[str, Any] = {"checked": False, "cite_rejections": 0, "ledger_shown": 0,
                                          "complete_rejections": 0, "autofilled": 0}

    def _mem_on(self, *names: str) -> bool:
        return bool(self.options & set(names or MEMORY_VARIANTS))

    def _mem_dict(self) -> dict[str, Any]:
        if not self._mem_on():
            return {}
        return {"memory": {"history": [dict(h) for h in self.history], "recorded": [dict(r) for r in self.recorded],
                           "ledger": [dict(e) for e in self.ledger], "flags": dict(self.mem_flags)}}

    def _mem_load(self, data: dict[str, Any]) -> None:
        mem = data.get("memory")
        if mem:
            self.history, self.recorded = [dict(h) for h in mem["history"]], [dict(r) for r in mem["recorded"]]
            self.ledger = [dict(e) for e in mem["ledger"]]
            self.mem_flags = {**self.mem_flags, **mem["flags"]}

    def _mem_observe(self, name: str, args: Any, out: ToolOutcome) -> None:
        """Keep what the agent received; feed the ledger from alarms it has seen."""
        if not self._mem_on(*HISTORY_VARIANTS) or name not in ENV_TOOLS:
            return
        step = int(self.env.step)
        self.history.append({"step": step, "tool": name, "args": args if isinstance(args, dict) else {},
                             "text": _text(out.result)})
        if self._mem_on(*LEDGER_VARIANTS) and name == "get_alarms":
            value = out.result.get("value") if isinstance(out.result, dict) else out.result
            for alarm in value if isinstance(value, list) else []:
                kind = ALARM_TYPE.get(alarm.get("code", ""))
                if kind and all(e["alarm"] != alarm.get("id") for e in self.ledger):
                    self.ledger.append({"type": kind, "step": alarm.get("raised_step"), "alarm": alarm.get("id"),
                                        "code": alarm.get("code")})

    def _mem_notices(self, step: int) -> list[str]:
        if not self._mem_on(*LEDGER_VARIANTS) or not self.ledger:
            return []
        left = int(getattr(self.env, "horizon", 0)) - 1 - step
        if len(self.ledger) > self.mem_flags["ledger_shown"] or left == 5:
            self.mem_flags["ledger_shown"] = len(self.ledger)
            rows = "; ".join(f"{e['type']} at step {e['step']} ({e['alarm']} {e['code']})" for e in self.ledger)
            return [f"EVENT LEDGER (kept by the harness from the alarms you have seen): {rows}"]
        return []

    def _steps_left(self) -> int:
        return int(getattr(self.env, "horizon", 0)) - 1 - int(self.env.step)

    def _mem_hold_finish(self, args: Any) -> ToolOutcome | None:
        """A finish the harness sends back instead of accepting; None lets it through."""
        if self._steps_left() < 1:
            return None
        if self._mem_on("mem_check") and not self.mem_flags["checked"]:
            self.mem_flags["checked"] = True
            return ToolOutcome({"value": None, "ok": False, "error": CHECK_NOTE})
        if self._mem_on("mem_cite") and self.mem_flags["cite_rejections"] < CITE_RETRIES:
            problems = self._unsupported(args)
            if problems:
                self.mem_flags["cite_rejections"] += 1
                return ToolOutcome({"value": None, "ok": False, "error": "NOT SUBMITTED: " + "; ".join(problems)
                                    + ". Fix or remove these events and call finish again."})
        if self._mem_on("mem_complete") and self.mem_flags["complete_rejections"] < CITE_RETRIES:
            missing = self._uncited(args)
            if missing:
                self.mem_flags["complete_rejections"] += 1
                rows = "; ".join(f"{e['type']} at step {e['step']} (alarm_id {e['alarm']}, {e['code']})"
                                 for e in missing)
                return ToolOutcome({"value": None, "ok": False, "error": "NOT SUBMITTED: the EVENT LEDGER has entries "
                                    f"your report leaves out: {rows}. Add each as an event with its alarm_id and "
                                    "call finish again."})
        return None

    @staticmethod
    def _events(args: Any) -> list[dict[str, Any]]:
        report = args.get("report") if isinstance(args, dict) else None
        events = report.get("events") if isinstance(report, dict) else None
        return [e for e in events if isinstance(e, dict)] if isinstance(events, list) else []

    def _uncited(self, args: Any) -> list[dict[str, Any]]:
        cited = {str(e.get("alarm_id")) for e in self._events(args) if e.get("alarm_id") is not None}
        return [e for e in self.ledger if str(e["alarm"]) not in cited]

    def _autofill(self, args: Any) -> Any:
        """Add each ledger entry the report does not cover (by alarm_id, or same type within AUTOFILL_NEAR steps)."""
        if not (isinstance(args, dict) and isinstance(args.get("report"), dict)):
            return args
        events = self._events(args)
        added = []
        for e in self.ledger:
            covered = any(str(x.get("alarm_id")) == str(e["alarm"]) for x in events) or any(
                x.get("type") == e["type"] and isinstance(x.get("step"), int) and isinstance(e["step"], int)
                and abs(x["step"] - e["step"]) <= AUTOFILL_NEAR for x in events)
            if not covered and isinstance(e["step"], int):
                added.append({"type": e["type"], "step": e["step"]})
        self.mem_flags["autofilled"] += len(added)
        return {**args, "report": {**args["report"], "events": [*events, *added]}}

    def _unsupported(self, args: Any) -> list[str]:
        report = args.get("report") if isinstance(args, dict) else None
        events = report.get("events") if isinstance(report, dict) else None
        out = []
        for e in events if isinstance(events, list) else []:
            if not isinstance(e, dict):
                continue
            kind, cite = e.get("type"), e.get("evidence_step")
            if not isinstance(cite, int):
                out.append(f"{kind} at step {e.get('step')} has no evidence_step")
                continue
            seen = [h for h in self.history if h["step"] == cite]
            if not any(shows(str(kind), h["text"]) for h in seen):
                out.append(f"{kind}: the tool result at step {cite} does not show it")
        return out

    def _strip_citations(self, args: Any) -> Any:
        """The report the judge sees has no evidence_step or alarm_id (citations are the harness's business)."""
        if not (isinstance(args, dict) and isinstance(args.get("report"), dict)):
            return args
        report = dict(args["report"])
        if isinstance(report.get("events"), list):
            report["events"] = [{k: v for k, v in e.items() if k not in ("evidence_step", "alarm_id")}
                                if isinstance(e, dict) else e for e in report["events"]]
        return {**args, "report": report}

    @staticmethod
    def _cite_spec(spec: dict[str, Any]) -> dict[str, Any]:
        """The finish schema with a required evidence_step on every event (mem_cite only)."""
        spec = json.loads(json.dumps(spec))
        item = spec["function"]["parameters"]["properties"]["report"]["properties"]["events"]["items"]
        item["properties"]["evidence_step"] = {"type": "integer",
                                               "description": "the step whose tool result showed this event"}
        item["required"] = [*item.get("required", []), "evidence_step"]
        return spec

    @staticmethod
    def _alarm_spec(spec: dict[str, Any]) -> dict[str, Any]:
        """The finish schema with an optional alarm_id on every event (mem_complete, mem_autofill)."""
        spec = json.loads(json.dumps(spec))
        item = spec["function"]["parameters"]["properties"]["report"]["properties"]["events"]["items"]
        item["properties"]["alarm_id"] = {"type": "string", "description": "id of the alarm that showed this event"}
        return spec

    # ---- tools ----------------------------------------------------------------------------------
    @tool(RecordEventArgs, "Record a reportable event the moment you see its evidence. The harness keeps the "
          "list across session resets.", enabled_by=("mem_notes",))
    def record_event(self, a: RecordEventArgs) -> ToolOutcome:
        if a.type not in EVENT_TYPES:
            return self.invalid(f"type must be one of {', '.join(EVENT_TYPES)}")  # type: ignore[attr-defined]
        if len(self.recorded) >= MAX_RECORDED:
            return self.invalid(f"at most {MAX_RECORDED} events")  # type: ignore[attr-defined]
        self.recorded.append({"type": a.type, "step": a.step, "evidence": a.evidence,
                              "recorded_at": int(self.env.step)})
        return ToolOutcome(self.ack(f"{len(self.recorded)} events recorded"))  # type: ignore[attr-defined]

    @tool(Args, "List the events you recorded with record_event.", enabled_by=("mem_notes",))
    def list_events(self, a: Args) -> ToolOutcome:
        return ToolOutcome(self.wrap([dict(r) for r in self.recorded]))  # type: ignore[attr-defined]

    @tool(SearchArgs, "Search every tool result you received this shift for a word (case-insensitive), e.g. an "
          "alarm code or a sensor name. Returns the newest matches with their steps.", enabled_by=("mem_search",))
    def search_history(self, a: SearchArgs) -> ToolOutcome:
        q = a.query.lower()
        hits = [h for h in self.history if q in (h["tool"] + " " + _text(h["args"]) + " " + h["text"]).lower()]
        shown = [{"step": h["step"], "tool": h["tool"], "args": h["args"], "result": h["text"][:RESULT_CHARS]}
                 for h in reversed(hits[-SEARCH_LIMIT:])]
        return ToolOutcome(self.wrap({"matches": len(hits), "newest": shown}))  # type: ignore[attr-defined]
