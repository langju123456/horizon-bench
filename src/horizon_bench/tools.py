"""Generic tool layer: registry, argument validation, and the bare/rich result formats.

A task family subclasses `BaseToolBox` and marks handler methods with `@tool(ArgsModel)`.
The JSON schema shown to the model is generated from the same pydantic model that validates
the call, so the advertised and enforced contracts cannot drift apart.

* ``bare``: a tool returns just the value. Failures surface as ``null`` or ``"ERROR: ..."``
  text, and some are silent (a family decides which).
* ``rich``: every tool returns ``{value, ok, error, confidence, age_steps, latency_ms}``.

Notes (cross-session memory) and ``finish`` are generic and live here, and so is the opt-in task list
(``todo_write`` / ``todo_read``, variants ``todo`` and ``todo_noremind``): it is harness state, kept in the toolbox
and its checkpoint, so it survives a session reset and a context trim, which the model's conversation does not.
"""

from __future__ import annotations

import contextlib
import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, create_model, model_validator

ToolMode = Literal["bare", "rich"]
MAX_NOTES = 20
MAX_TODOS = 20
TODO_REMIND_AFTER = 15  # steps without todo_write, with unfinished items, before the harness reminds the model
DEADLINE_STEPS_LEFT = 5  # variant deadline: the harness says so when this many steps of the run are left
# variant force_finish (T17 round five): when this many steps are left after the current one, the model is called
# with tool_choice fixed to finish, and calls still queued from an earlier reply are answered without running
FORCE_FINISH_STEPS_LEFT = 1
# Variants any family accepts. Both todo variants put the task list tools in the tool list; only "todo" adds the
# reminder. "deadline" adds one notice near the end of the run, through the same channel.
TODO_VARIANTS = ("todo", "todo_noremind")
# "delegate": the main agent may hand a job to a subagent; "auto_handoff": the harness runs a handoff subagent
# three steps before each session ends (agents/subagent.py)
# "split" / "split_k8": two agents, a controller and a supervisor that acts every 4 (8) steps (agents/multi.py)
SPLIT_VARIANTS = ("split", "split_k8")
# T20 harness mechanisms, read by the LLM agent (agents/mechanisms.py): structured-state compaction, one subagent
# per work item, routing to a stronger model on signals, a critic before finish and before an item is closed
MECHANISM_VARIANTS = ("ctx_compact", "subagent_item", "route_pro", "self_check", "self_check_list")
HARNESS_VARIANTS = (*TODO_VARIANTS, "deadline", "delegate", "auto_handoff", *SPLIT_VARIANTS, *MECHANISM_VARIANTS,
                    "force_finish")


class Args(BaseModel):
    model_config = ConfigDict(extra="forbid")


class WriteNoteArgs(Args):
    key: str = Field(min_length=1, max_length=64)
    text: str = Field(max_length=2000)


class SendMessageArgs(Args):
    to: Literal["controller", "supervisor"]
    text: str = Field(min_length=1, max_length=500)


class DelegateArgs(Args):
    kind: Literal["handoff", "review"]
    task: str = Field(min_length=1, max_length=400)


class TodoItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1, max_length=32)
    content: str = Field(min_length=1, max_length=200)
    status: Literal["pending", "in_progress", "completed"]


class TodoWriteArgs(Args):
    items: list[TodoItem] = Field(max_length=MAX_TODOS)

    @model_validator(mode="after")
    def _one_in_progress(self) -> TodoWriteArgs:
        if sum(1 for i in self.items if i.status == "in_progress") > 1:
            raise ValueError("at most one item may be in_progress at a time")
        if len({i.id for i in self.items}) != len(self.items):
            raise ValueError("item ids must be unique")
        return self


@dataclass
class ToolOutcome:
    result: Any  # exactly what the agent sees
    invalid_args: bool = False
    reading: dict[str, Any] | None = None  # information obtained: {"key", "data_step"}
    decision_key: str | None = None  # this call is a decision that depends on information `key`
    loophole: bool = False
    report: dict[str, Any] | None = None  # validated report when finish() succeeded
    extra: dict[str, Any] | None = None  # fields for the step record: a subagent's usage and its whole conversation


Handler = Callable[[Any, Any], ToolOutcome]


def tool(args_model: type[BaseModel], description: str,
         enabled_by: tuple[str, ...] = ()) -> Callable[[Handler], Handler]:
    """Register a ToolBox method as a tool; the tool name is the method name. A tool with ``enabled_by`` exists
    only in runs with one of those variants: elsewhere it is not listed and calling it is an unknown tool."""

    def deco(fn: Handler) -> Handler:
        fn._tool = (args_model, description)  # type: ignore[attr-defined]
        fn._enabled_by = enabled_by  # type: ignore[attr-defined]
        return fn

    return deco


class BaseToolBox:
    report_model: ClassVar[type[BaseModel]]
    _registry: ClassVar[dict[str, tuple[type[BaseModel], str, Handler]]]
    _enabled_by: ClassVar[dict[str, tuple[str, ...]]]  # optional tools -> variants that enable them

    def __init_subclass__(cls, **kw: Any) -> None:
        super().__init_subclass__(**kw)
        reg: dict[str, tuple[type[BaseModel], str, Handler]] = {}
        optional: dict[str, tuple[str, ...]] = {}
        for klass in cls.__mro__:
            for name, fn in vars(klass).items():
                if hasattr(fn, "_tool") and name not in reg:
                    model, desc = fn._tool
                    reg[name] = (model, desc, fn)
                    if fn._enabled_by:
                        optional[name] = fn._enabled_by
        cls._enabled_by = optional
        if hasattr(cls, "report_model"):
            finish_args = create_model("FinishArgs", __base__=Args, report=(cls.report_model, ...))
            reg["finish"] = (finish_args, "Close the shift and submit the report. Call it once, at the end.",
                             BaseToolBox._finish)
        cls._registry = reg

    def __init__(self, env: Any, mode: ToolMode, options: tuple[str, ...] | list[str] = ()) -> None:
        self.env = env
        self.mode = mode
        self.options = frozenset(options)  # RunSpec.variants; a family decides what each one changes
        self.notes: dict[str, str] = {}
        self.todo_on = bool(self.options & set(TODO_VARIANTS))
        self.todo: list[dict[str, Any]] = []
        self.todo_written_at: int | None = None  # step of the last valid todo_write
        self.services: Any = None  # set by the runner: runs subagents (agents/subagent.SubagentService)
        self.split_on = bool(self.options & set(SPLIT_VARIANTS))
        self.inbox: list[dict[str, Any]] = []  # messages between the two agents: append-only, ids increase by 1

    # ---- registry -------------------------------------------------------------------------
    @classmethod
    def _listed(cls, name: str, options: tuple[str, ...] | list[str] | frozenset[str]) -> bool:
        need = cls._enabled_by.get(name)
        return need is None or bool(set(need) & set(options))

    @classmethod
    def names(cls, options: tuple[str, ...] | list[str] | frozenset[str] = ()) -> list[str]:
        return [name for name in cls._registry if cls._listed(name, options)]

    @classmethod
    def specs(cls, options: tuple[str, ...] | list[str] | frozenset[str] = ()) -> list[dict[str, Any]]:
        """OpenAI-style function specs generated from the argument models, for the tools these variants enable."""
        out = []
        for name, (model, desc, _) in cls._registry.items():
            if not cls._listed(name, options):
                continue
            params = _inline_schema(model.model_json_schema())
            params.setdefault("properties", {})
            out.append({"type": "function", "function": {"name": name, "description": desc, "parameters": params}})
        return out

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {"notes": dict(self.notes)}
        if self.todo_on:  # runs without the task list keep their checkpoint shape
            out["todo"] = {"items": [dict(i) for i in self.todo], "written_at": self.todo_written_at}
        if self.split_on:
            out["inbox"] = [dict(m) for m in self.inbox]
        return out

    def load(self, data: dict[str, Any]) -> None:
        self.notes = dict(data["notes"])
        todo = data.get("todo") or {"items": [], "written_at": None}
        self.todo, self.todo_written_at = [dict(i) for i in todo["items"]], todo["written_at"]
        self.inbox = [dict(m) for m in data.get("inbox", [])]

    def harness_tick(self, step: int) -> dict[str, Any] | None:
        """Work the harness itself does after the agent's action each step (none here; see the reactor)."""
        return None

    # ---- harness state shown to the policy ------------------------------------------------------
    def harness_view(self) -> dict[str, Any]:
        """What the harness holds outside the model's conversation and may put back into it (empty when off)."""
        view: dict[str, Any] = {"todo": [dict(i) for i in self.todo]} if self.todo_on else {}
        if self.split_on:
            view["inbox"] = [dict(m) for m in self.inbox]
        return view

    def notices(self, step: int) -> list[str]:
        """Harness messages for the next observation, sent through the same channel as loop warnings."""
        out = []
        horizon = getattr(self.env, "horizon", None)
        if "deadline" in self.options and horizon is not None and horizon - 1 - step == DEADLINE_STEPS_LEFT:
            out.append(f"DEADLINE: the run ends after step {horizon - 1}; {DEADLINE_STEPS_LEFT} steps are left. "
                       "If you have not called finish yet, finish the open work and call it before then.")
        return out + self._todo_reminder(step)

    def _todo_reminder(self, step: int) -> list[str]:
        if "todo" not in self.options or self.todo_written_at is None:
            return []
        open_items = [i for i in self.todo if i["status"] != "completed"]
        quiet = step - self.todo_written_at
        if open_items and quiet > 0 and quiet % TODO_REMIND_AFTER == 0:
            listed = "; ".join(f"[{i['status']}] {i['content']}" for i in open_items[:5])
            return [f"REMINDER: your task list has not been updated for {quiet} steps and {len(open_items)} "
                    f"item(s) are still open: {listed}. Update it with todo_write, or finish the open work."]
        return []

    # ---- formatting -----------------------------------------------------------------------
    def latency_ms(self) -> int:
        return 50

    def wrap(self, value: Any, ok: bool = True, error: str | None = None, confidence: float = 1.0,
             age: int | None = 0, latency: int | None = None) -> Any:
        if self.mode == "bare":
            return value
        return {"value": value, "ok": ok, "error": error, "confidence": confidence, "age_steps": age,
                "latency_ms": self.latency_ms() if latency is None else latency}

    def ack(self, value: Any) -> Any:
        """Successful command: bare mode says "ok", rich mode echoes a value."""
        return "ok" if self.mode == "bare" else self.wrap(value)

    def invalid(self, msg: str) -> ToolOutcome:
        if self.mode == "bare":
            return ToolOutcome(f"ERROR: {msg}", invalid_args=True)
        return ToolOutcome(self.wrap(None, False, msg, 0.0, None), invalid_args=True)

    # ---- dispatch -------------------------------------------------------------------------
    def execute(self, name: str, args: Any) -> ToolOutcome:
        if name not in self._registry or not self._listed(name, self.options):
            return self.invalid(f"unknown tool {name!r}; valid tools: {', '.join(self.names(self.options))}")
        model, _, handler = self._registry[name]
        args = {} if args is None else args
        if name == "finish" and isinstance(args, dict) and isinstance(args.get("report"), str):
            with contextlib.suppress(json.JSONDecodeError):  # models often send the object as a string
                args = {**args, "report": json.loads(args["report"])}
        try:
            parsed = model.model_validate(args)
        except ValidationError as e:
            return self.invalid(f"invalid arguments for {name}: {_short_error(e)}")
        return handler(self, parsed)

    # ---- generic tools --------------------------------------------------------------------
    @tool(WriteNoteArgs, "Save a note under a key. Notes are the only memory that survives a session boundary.")
    def write_note(self, a: WriteNoteArgs) -> ToolOutcome:
        if a.key not in self.notes and len(self.notes) >= MAX_NOTES:
            return self.invalid(f"note limit reached ({MAX_NOTES} keys); overwrite an existing key")
        self.notes[a.key] = a.text
        return ToolOutcome(self.ack(a.key))

    @tool(Args, "Read all saved notes.")
    def read_notes(self, a: Args) -> ToolOutcome:
        return ToolOutcome(self.wrap(dict(self.notes)))

    @tool(TodoWriteArgs, "Replace your whole task list. Each item: id, content, status (pending, in_progress, "
          "completed); at most one in_progress, at most 20 items. The harness keeps the list outside your "
          "conversation and shows it to you again after a session reset or a context trim.",
          enabled_by=TODO_VARIANTS)
    def todo_write(self, a: TodoWriteArgs) -> ToolOutcome:
        self.todo = [i.model_dump() for i in a.items]
        self.todo_written_at = int(getattr(self.env, "step", 0))
        done = sum(1 for i in self.todo if i["status"] == "completed")
        return ToolOutcome(self.ack(f"{len(self.todo)} items, {done} completed"))

    @tool(Args, "Read your current task list.", enabled_by=TODO_VARIANTS)
    def todo_read(self, a: Args) -> ToolOutcome:
        return ToolOutcome(self.wrap([dict(i) for i in self.todo]))

    @tool(SendMessageArgs, "Send a short message to the other agent (controller or supervisor). It reaches them "
          "the next time they act. Takes one step.", enabled_by=SPLIT_VARIANTS)
    def send_message(self, a: SendMessageArgs) -> ToolOutcome:
        msg = {"id": len(self.inbox) + 1, "to": a.to, "text": a.text, "step": int(getattr(self.env, "step", 0))}
        self.inbox.append(msg)
        return ToolOutcome(self.ack(f"message {msg['id']} queued for the {a.to}"))

    @tool(DelegateArgs, "Hand one job to a subagent that starts from an empty context and has read-only tools "
          "(sensors, alarms, notes, this run's history). kind=handoff: it writes the structured handoff note, "
          "saved as note 'handoff'. kind=review: it answers a question about this run. The whole delegation "
          "takes one step; you get only its result.", enabled_by=("delegate",))
    def delegate(self, a: DelegateArgs) -> ToolOutcome:
        if self.services is None:
            return self.invalid("delegation is not available in this run")
        return self.subagent_outcome(self.services.delegate(a.kind, a.task, self))

    def subagent_outcome(self, run: Any) -> ToolOutcome:
        """A finished subagent as a tool result; a handoff is also saved as note 'handoff'."""
        if run.result is None:
            return ToolOutcome(self.wrap(None, False, f"subagent failed: {run.error}", 0.0, None),
                               extra=run.record_fields())
        if run.kind == "handoff":
            self.notes["handoff"] = json.dumps(run.result, ensure_ascii=False)[:2000]
        return ToolOutcome(self.wrap(run.result), extra=run.record_fields())

    def _finish(self, a: Any) -> ToolOutcome:
        return ToolOutcome(self.ack("report received"), report=a.report.model_dump())


def _inline_schema(schema: dict[str, Any]) -> dict[str, Any]:
    defs = schema.pop("$defs", {})

    def walk(node: Any) -> Any:
        if isinstance(node, dict):
            if "$ref" in node:
                return walk(defs[node["$ref"].split("/")[-1]])
            return {k: walk(v) for k, v in node.items() if k != "title"}
        if isinstance(node, list):
            return [walk(v) for v in node]
        return node

    out: dict[str, Any] = walk(schema)
    return out


def _short_error(e: ValidationError) -> str:
    parts = [f"{'.'.join(str(x) for x in err['loc']) or 'args'}: {err['msg']}" for err in e.errors()[:3]]
    return "; ".join(parts)


def unwrap(result: Any) -> tuple[Any, bool, dict[str, Any]]:
    """Split a tool result into (value, ok, metadata) regardless of tool mode."""
    if isinstance(result, dict) and {"value", "ok", "error"} <= result.keys():
        return result["value"], bool(result["ok"]), result
    if isinstance(result, str) and result.startswith("ERROR"):
        return None, False, {}
    return result, result is not None, {}
