"""Subagents (T4): one job in a fresh context, read-only tools, a validated result handed back as one tool result.

The main agent calls ``delegate(kind, task)`` (variant ``delegate``), or the harness runs a ``handoff`` subagent by
itself three steps before each session ends (variant ``auto_handoff``). Either way:

* The subagent has its own message list. Only its final, validated result reaches the main conversation (as the
  ``delegate`` tool result, or as note ``handoff``); its intermediate messages go into the step's record as
  ``subagent``, marked, never into the main context.
* Its tools are read-only: ``read_sensor``, ``get_alarms``, ``read_notes`` (run on a copy of the toolbox, so its
  reads change nothing the main agent depends on) and ``read_history`` (what this run's agent called and saw,
  from the store: never the hidden true state). Anything else, ``delegate`` included, is refused: no actuators,
  no ``finish``, no recursion.
* The whole delegation is one plant step; the subagent's reads all see that step's plant. Its tokens and cost
  are recorded on that step (``sub_*`` fields) and counted in the run's cost.
"""

from __future__ import annotations

import copy
import json
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from horizon_bench.compaction import Seen, Since
from horizon_bench.prefix_cache import reported_cached_tokens
from horizon_bench.tools import _inline_schema

READONLY_TOOLS = ("read_sensor", "get_alarms", "read_notes")
MAX_ROUNDS = 6
MIN_MAX_TOKENS = 2048  # a handoff note is longer than an ordinary tool call; a cut-off submit cannot be parsed
AUTO_HANDOFF_TASK = ("The session ends in three steps and the next operator starts with an empty context. Write the "
                     "handoff note they need to continue safely.")


class HandoffNote(BaseModel):
    """The fixed template a handoff must fill."""

    model_config = ConfigDict(extra="ignore")
    settings: dict[str, Any] = Field(description="each control you can see was set -> its current value")
    temperature_trend: str = Field(description="one line: the temperature over the last ~20 steps, with steps")
    open_problems: list[Since] = Field(default_factory=list)
    unacknowledged_alarms: list[str] = Field(default_factory=list)
    events_seen: list[Seen] = Field(default_factory=list, description="every disturbance seen, with its step")
    next_steps: list[str] = Field(default_factory=list)


class ReviewAnswer(BaseModel):
    model_config = ConfigDict(extra="ignore")
    answer: str
    evidence_steps: list[int] = Field(default_factory=list, description="steps of the history the answer rests on")


RESULT_MODELS: dict[str, type[BaseModel]] = {"handoff": HandoffNote, "review": ReviewAnswer}
SYSTEM = {
    "handoff": "You are a subagent helping a chemical-reactor operator. Read what you need with your read-only "
               "tools, then call submit with the handoff note. Use only what the tools show; keep step numbers "
               "exact.",
    "review": "You are a subagent helping a chemical-reactor operator. Read this run's history and what you need "
              "with your read-only tools, then call submit with the answer and the steps it rests on.",
}
HISTORY_SPEC = {"type": "function", "function": {
    "name": "read_history",
    "description": "What the operator called and saw at steps from_step..to_step of this run (at most 30 steps).",
    "parameters": {"type": "object", "properties": {"from_step": {"type": "integer"}, "to_step": {"type": "integer"}},
                   "required": ["from_step", "to_step"]}}}


def submit_spec(kind: str) -> dict[str, Any]:
    schema = _inline_schema(RESULT_MODELS[kind].model_json_schema())  # no $ref: some providers reject them
    return {"type": "function", "function": {"name": "submit", "description": "Hand the result back. Ends the job.",
                                             "parameters": schema}}


@dataclass
class SubagentRun:
    kind: str
    task: str
    result: dict[str, Any] | None
    error: str | None
    calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cached_tokens: int = 0
    latency_ms: float = 0.0
    messages: list[dict[str, Any]] = field(default_factory=list)

    def record_fields(self) -> dict[str, Any]:
        """Added to the step's record: usage for cost, and the whole subagent conversation, marked."""
        return {"sub_calls": self.calls, "sub_prompt_tokens": self.prompt_tokens,
                "sub_completion_tokens": self.completion_tokens, "sub_cached_tokens": self.cached_tokens,
                "sub_latency_ms": self.latency_ms,
                "subagent": {"kind": self.kind, "task": self.task, "result": self.result, "error": self.error,
                             "messages": self.messages}}


class SubagentService:
    """Runs subagents for one run. ``chat`` posts one chat-completions payload and returns the JSON reply."""

    def __init__(self, chat: Callable[[dict[str, Any]], dict[str, Any]], params: dict[str, Any],
                 history: Callable[[int, int], list[dict[str, Any]]], max_rounds: int = MAX_ROUNDS) -> None:
        self.chat, self.params, self.history, self.max_rounds = chat, params, history, max_rounds

    def delegate(self, kind: str, task: str, toolbox: Any) -> SubagentRun:
        services, toolbox.services = toolbox.services, None
        try:
            sandbox = copy.deepcopy(toolbox)  # reads on the copy cannot change the main agent's toolbox state
        finally:
            toolbox.services = services
        step = int(getattr(toolbox.env, "step", 0))
        tools = [s for s in toolbox.specs(toolbox.options) if s["function"]["name"] in READONLY_TOOLS]
        tools += [HISTORY_SPEC, submit_spec(kind)]
        run = SubagentRun(kind, task, None, None)
        run.messages = [{"role": "system", "content": SYSTEM[kind]},
                        {"role": "user", "content": f"Current step: {step}. Task: {task}"}]
        for _ in range(self.max_rounds):
            t0 = time.perf_counter()
            try:
                data = self.chat({**self.params, "messages": run.messages, "tools": tools, "tool_choice": "auto"})
                msg = data["choices"][0]["message"]
            except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as e:  # reported, not raised
                run.latency_ms += (time.perf_counter() - t0) * 1000
                run.error = f"{type(e).__name__}: {str(e)[:160]}"
                return run
            run.latency_ms += (time.perf_counter() - t0) * 1000
            usage = data.get("usage") or {}
            run.calls += 1
            run.prompt_tokens += int(usage.get("prompt_tokens") or 0)
            run.completion_tokens += int(usage.get("completion_tokens") or 0)
            run.cached_tokens += int(reported_cached_tokens(usage) or 0)
            run.messages.append({k: v for k, v in msg.items() if k in ("role", "content", "tool_calls",
                                                                        "reasoning_content")})
            calls = msg.get("tool_calls") or []
            if not calls:
                run.messages.append({"role": "user", "content": "Call a tool: read what you need, then submit."})
                continue
            for c in calls:
                name = c["function"]["name"]
                try:
                    args = json.loads(c["function"].get("arguments") or "{}")
                except ValueError:
                    args = None
                if name == "submit" and not isinstance(args, dict):
                    content = ("ERROR: the submit arguments are not one complete JSON object (cut off?). Send it "
                               "again, shorter.")
                elif name == "submit":
                    try:
                        run.result = RESULT_MODELS[kind].model_validate(args).model_dump()
                    except ValidationError as e:
                        content = f"ERROR: the result does not fit the template: {str(e)[:300]}"
                    else:
                        run.messages.append({"role": "tool", "tool_call_id": c["id"], "content": "submitted"})
                        return run
                elif name in READONLY_TOOLS:
                    content = json.dumps(sandbox.execute(name, args).result, ensure_ascii=False)
                elif name == "read_history" and isinstance(args, dict):
                    a, b = int(args.get("from_step", 0)), int(args.get("to_step", step))
                    a, b = max(0, min(a, b)), min(b, step - 1)
                    content = json.dumps(self.history(max(a, b - 29), b), ensure_ascii=False)
                else:
                    content = f"ERROR: {name!r} is not available to a subagent (read-only tools and submit only)"
                run.messages.append({"role": "tool", "tool_call_id": c["id"], "content": content})
        run.error = f"no valid submit in {self.max_rounds} rounds"
        return run


class RecordedSubagents:
    """For replay: hands back the subagent result recorded at each step instead of calling a model."""

    def __init__(self, records: list[dict[str, Any]]) -> None:
        self.by_step = {r["step"]: r for r in records if "subagent" in r}

    def delegate(self, kind: str, task: str, toolbox: Any) -> SubagentRun:
        r = self.by_step.get(int(getattr(toolbox.env, "step", -1)))
        if r is None:
            return SubagentRun(kind, task, None, "no recorded subagent at this step")
        s = r["subagent"]
        return SubagentRun(kind, task, s["result"], s["error"], r["sub_calls"], r["sub_prompt_tokens"],
                           r["sub_completion_tokens"], r["sub_cached_tokens"], r["sub_latency_ms"], s["messages"])
