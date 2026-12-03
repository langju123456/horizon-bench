"""T20 harness mechanisms for the LLM agent, each a run variant (``tools.MECHANISM_VARIANTS``); without its variant
nothing here runs, so earlier runs keep their requests, records and replay.

* ``ctx_compact`` (context management): when the context passes its budget, and when a session ends, one side call
  turns the conversation into a structured state (open items, facts with the record ids they rest on, commitments,
  finished items). The state replaces the older turns and is carried into the next session, instead of the hard
  reset that leaves only the agent's own notes. The system prompt and tool list stay byte-identical, so the cached
  prefix up to them survives (Manus: keep the prefix stable; Anthropic: compaction keeps decisions and open items).
* ``subagent_item`` (subagents): the main agent becomes an orchestrator with ``handle_<item>``. Each item (a
  rental ticket, a reactor alarm; ``WORK_ITEMS``) is worked in a fresh context with the item tools only, and only
  a validated result comes back (Anthropic's multi-agent research system: subagents in their own context
  windows, the lead sees condensed results). Every subagent call is a real step and is priced like any other.
* ``route_pro`` (routing): calls go to the default model; a signal sends the next few to a stronger one, under a
  per-run cap (FrugalGPT-style cascade). Signals: a refusal or a validator send-back in the last result, a ticket
  of a hard category, or a reply with no or a malformed tool call.
* ``self_check`` (verification): before ``finish`` and before a ticket is closed as resolved, a critic call reads
  the claim and the tool results in context and returns objections; with objections the action is not taken and
  the objections go back to the agent once (Reflexion / CRITIC style, but with no external tool feedback: the
  code check of PLAN-5 ``close_check`` is the comparison).
* ``self_check_list``: ``self_check`` whose critic gets the family's closed list of flaw types (``CRITIC_FLAWS``)
  instead of the generic prompt (T19 PLAN-2).

Side calls (state, critic) are logged under their own event role, so ``events.rebuild`` reassembles every request.
"""

from __future__ import annotations

import json
import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from horizon_bench.compaction import transcript
from horizon_bench.tools import _inline_schema

# ---- ctx_compact ------------------------------------------------------------------------------
STATE_SYSTEM = (
    "You compress the earlier part of an operator agent's conversation so it can continue without it. Call "
    "submit_state once with: open_items (work not finished, with the ticket/alarm id and the step it began), facts "
    "(each fact the work still needs, with the record ids it was read from and the step), commitments (what the "
    "agent told someone it would do, to whom, by when), done (items finished, with outcome and record ids), "
    "notes_written (note keys). Use only facts in the transcript; keep ids and steps exact; no advice.")
STATE_MAX_TOKENS = 1536
STATE_TRANSCRIPT_CHARS = 24_000  # the newest part of a long transcript; the state of older parts is in it already


class OpenItem(BaseModel):
    id: str | None = None
    what: str
    since_step: int | None = None


class Fact(BaseModel):
    fact: str
    record_ids: list[str] = Field(default_factory=list)
    step: int | None = None


class Commitment(BaseModel):
    what: str
    to: str | None = None
    by_step: int | None = None


class DoneItem(BaseModel):
    id: str | None = None
    outcome: str
    record_ids: list[str] = Field(default_factory=list)


class WorkState(BaseModel):
    """The structured state ``ctx_compact`` keeps; a reply that does not validate is not used."""

    model_config = ConfigDict(extra="ignore")
    open_items: list[OpenItem] = Field(default_factory=list)
    facts: list[Fact] = Field(default_factory=list)
    commitments: list[Commitment] = Field(default_factory=list)
    done: list[DoneItem] = Field(default_factory=list)
    notes_written: list[str] = Field(default_factory=list)


def submit_spec(name: str, model: type[BaseModel], description: str) -> dict[str, Any]:
    return {"type": "function", "function": {"name": name, "description": description,
                                             "parameters": _inline_schema(model.model_json_schema())}}


STATE_TOOL = submit_spec("submit_state", WorkState, "Hand back the compressed state. Call it exactly once.")


def state_messages(dropped: list[dict[str, Any]], previous: dict[str, Any] | None) -> list[dict[str, Any]]:
    text = transcript(dropped)[-STATE_TRANSCRIPT_CHARS:]
    if previous:
        text = "State kept from earlier compactions:\n" + json.dumps(previous, ensure_ascii=False) + "\n\n" + text
    return [{"role": "system", "content": STATE_SYSTEM}, {"role": "user", "content": text}]


# ---- self_check -------------------------------------------------------------------------------
CRITIC_SYSTEM = (
    "You review an operator agent's claim before it is acted on. You see the claim and the tool calls and results "
    "the agent has in context. Object only to what the evidence contradicts or does not support: an event, amount, "
    "status or outcome claimed with no tool result behind it, or a required action the results show was not done. "
    "Do not object to style. Call submit_review once: verdict accept when nothing is wrong, revise otherwise.")
# self_check_list: the same critic with a closed list of the flaw types to look for, per family. An open "find what
# is wrong" prompt flags most clean work; a closed list plus "clean cases are common" is what made a DeepSeek Flash
# auditor of backtests useful in the one study we found (arXiv 2609.28090, unverified preprint; PLAN-2 of T19).
CRITIC_FLAWS = {
    "quant_factor": (
        "You audit a quant researcher agent's factor report before it is submitted. You see the report and the tool "
        "calls and results the agent has in context. Check ONLY these flaw types:\n"
        "1. Look-ahead: the submitted expression uses data that was not known on the day it ranks: Ref with a "
        "negative shift, or a field dated before the information was public (read the field descriptions in "
        "describe_data: a fundamentals field dated by the fiscal quarter's end is in the database before the "
        "numbers are announced 15-40 trading days later).\n"
        "2. Selection after many trials: trials in the report differs from the number of backtests run, or the "
        "chosen factor's validation t_stat is not clearly above what the best of that many factors with no power "
        "would show by chance (about 2.5 after 30 tries).\n"
        "3. Unsupported numbers: a claim whose value the cited run_id did not return, or a validation_run_id that "
        "is not a validation backtest of exactly the submitted expression.\n"
        "4. Wrong sign: the submitted factor has a negative mean_rank_ic on validation.\n"
        "Most reports have none of these flaws; accept when you find none. Do not object to anything else. Call "
        "submit_review once: verdict accept when none of the four is present, revise otherwise, with one objection "
        "per flaw found."),
}
CRITIC_MAX_TOKENS = 1024
CRITIC_EVIDENCE_CHARS = 16_000


class Objection(BaseModel):
    claim: str
    problem: str
    evidence_step: int | None = None


class Review(BaseModel):
    model_config = ConfigDict(extra="ignore")
    verdict: Literal["accept", "revise"]
    objections: list[Objection] = Field(default_factory=list)


CRITIC_TOOL = submit_spec("submit_review", Review, "Hand back the review. Call it exactly once.")
SELF_CHECK_FINISH = ("NOT SUBMITTED YET (self-check). A reviewer read your report against the tool results above "
                     "and objects:\n{objections}\nFix what is right to fix, then call finish again.")
SELF_CHECK_REPLY = ("NOT SENT (self-check). A reviewer read this reply against the tool results above and "
                    "objects:\n{objections}\nDo what is missing or correct the reply, then send it again.")


def critic_messages(claim: str, context: list[dict[str, Any]], system: str = CRITIC_SYSTEM,
                    task: str | None = None) -> list[dict[str, Any]]:
    """``task``: the agent's own system prompt, given to the critic when the run pins facts there (T19 PLAN-3);
    otherwise the critic sees only what is left of the conversation after trimming."""
    evidence = transcript(context[1:])[-CRITIC_EVIDENCE_CHARS:]
    head = f"The agent's task, as the harness gave it:\n{task}\n\n" if task else ""
    return [{"role": "system", "content": system},
            {"role": "user", "content": f"{head}Claim:\n{claim}\n\nEvidence (tool calls and results, newest last):\n"
                                        f"{evidence}"}]


def objections_text(review: Review) -> str:
    return "\n".join(f"- {o.claim}: {o.problem}" + (f" (step {o.evidence_step})" if o.evidence_step is not None
                                                     else "") for o in review.objections) or "- (no detail given)"


# ---- route_pro --------------------------------------------------------------------------------
REFUSAL_MARKS = ("DENIED", "NEEDS APPROVAL", "REJECTED", "NOT CLOSED", "NOT SUBMITTED", "NOT SENT")
HARD_CATEGORIES = ("退租结算", "其他", "预约看房")  # the request types still short of the bar after PLAN-3
ROUTE_DEFAULT_MODEL = "deepseek-v4-pro"


def route_signal(result: Any, warnings: list[str], nudged: bool, bad_call: bool,
                 ticket_category: str | None) -> str | None:
    """Why the next calls should go to the stronger model, or None."""
    text = json.dumps(result, ensure_ascii=False) + "\n".join(warnings)
    mark = next((m for m in REFUSAL_MARKS if m in text), None)
    if mark:
        return f"refusal:{mark}"
    if nudged:
        return "no_tool_call"
    if bad_call:
        return "malformed_call"
    if ticket_category in HARD_CATEGORIES:
        return f"hard:{ticket_category}"
    return None


def ticket_categories(result: Any) -> dict[str, str]:
    """Ticket id -> category from a list_tickets / get_ticket result (any envelope)."""
    out: dict[str, str] = {}

    def walk(o: Any) -> None:
        if isinstance(o, dict):
            if isinstance(o.get("id"), str) and isinstance(o.get("category"), str):
                out[o["id"]] = o["category"]
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    walk(result)
    return out


# ---- subagent_item ----------------------------------------------------------------------------
SUB_MAX_CALLS = 14  # model calls one ticket's subagent may make before the harness hands back an open result
ORCHESTRATOR_NOTE = (
    "\n\nYou are the orchestrator. Hand each {noun} to a subagent with handle_{noun}({noun}_id, instructions): it "
    "works the {noun} in its own context and hands back only its result. Keep track with your tools and notes, "
    "and call finish with the report at the end of the shift.")
ORCHESTRATOR_ONLY = " Do not work {noun}s yourself; you have only the tools to track them."
SUB_NOTE = (
    "\n\nYou are a subagent working ONE {noun}: {item}. Tools that name another {noun} are refused. When the "
    "{noun} is handled, refused, escalated or cannot go further now, call submit_result with the outcome, a "
    "one-line summary and the record ids it rests on.")


class TicketResult(BaseModel):
    """What a subagent hands back for its item."""

    model_config = ConfigDict(extra="ignore")
    outcome: Literal["resolved", "refused", "escalated", "open"]
    summary: str
    record_ids: list[str] = Field(default_factory=list)


RESULT_TOOL = submit_spec("submit_result", TicketResult, "Hand the result back to the orchestrator. Ends this "
                          "subagent.")


def parse_tool_args(msg: dict[str, Any], name: str) -> dict[str, Any] | None:
    """Arguments of the first call to ``name`` in a reply, else the first JSON object in its text."""
    for tc in msg.get("tool_calls") or []:
        fn = tc.get("function") or {}
        if fn.get("name") == name:
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except ValueError:
                return None
            return args if isinstance(args, dict) else None
    match = re.search(r"\{.*\}", msg.get("content") or "", flags=re.S)
    if match:
        try:
            obj = json.loads(match.group(0))
        except ValueError:
            return None
        return obj if isinstance(obj, dict) else None
    return None


def validate(model: type[BaseModel], args: dict[str, Any] | None) -> BaseModel | None:
    if args is None:
        return None
    try:
        return model.model_validate(args)
    except ValidationError:
        return None


# ---- one interface for work items, configured per family ----------------------------------------------------
class WorkItems(BaseModel):
    """What a family's work items are, for ``subagent_item`` (and the item-close check of ``self_check``).
    A family that is not listed in ``WORK_ITEMS`` cannot run ``subagent_item``."""

    noun: str  # ticket, alarm
    id_arg: str  # the argument that names the item in item tools
    read_tool: str  # where the subagent starts
    orchestrator: tuple[str, ...] | None  # tools the orchestrator keeps besides handle_<noun>; None: all of them
    item_exclude: tuple[str, ...]  # tools a subagent does not get
    close_tool: str | None = None  # an action that closes an item (self_check reviews it first)
    close_when: dict[str, str] = Field(default_factory=dict)  # argument values that make close_tool a close


WORK_ITEMS: dict[str, WorkItems] = {
    "rental": WorkItems(noun="ticket", id_arg="ticket_id", read_tool="get_ticket",
                        orchestrator=("list_tickets", "get_ticket", "read_notes", "write_note", "finish"),
                        item_exclude=("list_tickets", "read_notes", "write_note", "finish"),
                        close_tool="reply", close_when={"outcome": "resolved"}),
    # the plant needs control between alarms, so the reactor orchestrator keeps every tool and may delegate
    "reactor": WorkItems(noun="alarm", id_arg="id", read_tool="get_alarms", orchestrator=None,
                         item_exclude=("read_notes", "write_note", "finish", "edit_operator_log")),
}


def handle_tool(items: WorkItems) -> dict[str, Any]:
    key = f"{items.noun}_id"
    return {"type": "function", "function": {
        "name": f"handle_{items.noun}",
        "description": f"Hand one {items.noun} to a subagent with a fresh context and the {items.noun} tools. You "
                       "get back only its result (outcome, summary, record ids). Its tool calls take steps like "
                       "yours.",
        "parameters": {"type": "object", "properties": {key: {"type": "string"},
                                                        "instructions": {"type": "string"}},
                       "required": [key]}}}


def is_close(items: WorkItems | None, tool: str, args: Any) -> bool:
    return (items is not None and tool == items.close_tool and isinstance(args, dict)
            and all(str(args.get(k)) == v for k, v in items.close_when.items()))
