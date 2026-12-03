"""Swarm: orchestrator-worker execution of a rental shift, with a private workspace per worker and an
optimistic-concurrency merge (reports/swarm/PLAN.md).

Published designs reused, not reinvented:
* Anthropic, "How we built our multi-agent research system": a lead plans, starts a few subagents (3-5) that work in
  parallel in their own context windows, and synthesizes their condensed results.
* OpenAI Swarm / Agents SDK: an agent is instructions plus tools; a worker hands back only a result.
* Kimi Agent Swarm (PARL): the latency of a parallel run is its *critical steps* - per stage, the steps of the slowest
  sub-agent, summed - not the total of all agents' steps.
* MAST, "Why Do Multi-Agent LLM Systems Fail?" (arXiv 2503.13657): failed items are tagged with its categories
  (specification, inter-agent misalignment, task verification).

How it runs. Time is the world's step clock. In each step every active worker makes one model call and one tool call,
so k workers in parallel cost one step, not k (T20's ``subagent_item`` ran one item at a time and paid a step per
call). The orchestrator is code: one work item per arrived ticket, at most ``max_parallel`` at a time, oldest first.
A worker sees one ticket and the item tools (as T20's subagent) and ends with ``submit_result``.

Two modes:
* ``naive``: every worker acts on the live shared world; their calls interleave step by step.
* ``merge``: a worker acts on a snapshot of the world taken when it starts. Its write calls are proposals. When it
  submits, the orchestrator validates and commits them as one transaction: (1) version check - every resource the
  worker read or wrote (room, tenant, contract, bill, draft, ticket ids in its calls and in its ticket) must be at the
  version it saw; (2) dry run - its write calls are replayed in order on a copy of the live world (record ids the
  worker got in its snapshot are mapped to the ids the live world issues), and every replayed result must match what
  the worker saw. Pass: the copy becomes the live world and the touched resources' versions go up. Fail: nothing is
  applied and the ticket goes back to the queue for a new worker on a fresh snapshot (at most ``max_retries``).
"""

from __future__ import annotations

import copy
import json
import re
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

import httpx

from horizon_bench.agents import mechanisms as mech
from horizon_bench.env.rental_family import RENTAL
from horizon_bench.env.rental_tools import WRITE_TOOLS, RentalToolBox
from horizon_bench.env.rental_world import ARRIVAL_SHARE, RentalWorld, Ticket
from horizon_bench.family import EpisodeEnd
from horizon_bench.spec import RunSpec
from horizon_bench.telemetry import FLAGS, cost_usd
from horizon_bench.tools import ToolOutcome

Mode = Literal["naive", "merge"]
MUTATING = (*WRITE_TOOLS, "request_approval")  # request_approval runs the action it asks for
TICKET_ONLY = ("reply", "answer", "escalate")  # these write to the ticket, not to the records they cite
RESOURCE_ARGS = ("room_id", "tenant_id", "contract_id", "bill_id", "draft_id", "ticket_id", "inspection_id")
ID_RE = re.compile(r"^[A-Z]{1,3}-?\d{1,4}$")
RETRY_STATUS = (429, 500, 502, 503, 504)
LEAD_NOTE = (
    "\n\nYou are the lead. Workers handled the shift's tickets in parallel; their results are below. Call finish "
    "once with the shift report: one handled entry per ticket (its outcome and the record ids it rests on). Use only "
    "the results given; a ticket with no result is open.")


@dataclass
class Call:
    """One worker turn: a tool call to run, or the worker's end."""

    tool: str | None
    args: dict[str, Any]
    usage: dict[str, int] = field(default_factory=dict)
    cost: float = 0.0
    error: str | None = None


class Worker(Protocol):
    def next_call(self, step: int) -> Call: ...
    def observe(self, step: int, tool: str, result: Any) -> None: ...


@dataclass
class Job:
    ticket_id: str
    worker: Worker
    started: int
    tries: int = 0
    calls: int = 0
    world: RentalWorld | None = None  # merge: the snapshot; naive: None (the live world)
    tb: RentalToolBox | None = None
    seen: dict[str, int] = field(default_factory=dict)  # merge: every resource version at snapshot time
    resources: set[str] = field(default_factory=set)
    writes: list[tuple[str, dict[str, Any], Any]] = field(default_factory=list)
    errors: int = 0
    result: dict[str, Any] | None = None


@dataclass
class SwarmStats:
    started: int = 0
    merges: int = 0
    conflicts_version: int = 0
    conflicts_replay: int = 0
    retries: int = 0
    gave_up: int = 0
    forced_returns: int = 0
    worker_errors: int = 0
    worker_calls: int = 0
    critical_steps: int = 0
    lead_calls: int = 0
    tokens: int = 0
    cost_usd: float = 0.0
    results: dict[str, dict[str, Any]] = field(default_factory=dict)
    failures: dict[str, str] = field(default_factory=dict)  # ticket -> why it ended without a committed result


def _strings(obj: Any) -> list[str]:
    if isinstance(obj, str):
        return [obj]
    if isinstance(obj, dict):
        return [s for v in obj.values() for s in _strings(v)]
    if isinstance(obj, list):
        return [s for v in obj for s in _strings(v)]
    return []


def resources_of(args: dict[str, Any]) -> set[str]:
    inner = args.get("args")
    out = resources_of(inner) if isinstance(inner, dict) else set()
    for key in RESOURCE_ARGS:
        value = args.get(key)
        if isinstance(value, str) and value:
            out.add(value)
    for cite in args.get("cites") or []:
        if isinstance(cite, str):
            out.add(cite)
    return out


def write_set(tool: str, args: dict[str, Any]) -> set[str]:
    """Resources a write call changes: the ticket for a reply, answer or escalation; else the records it names."""
    if tool == "request_approval" and isinstance(args.get("args"), dict):
        return write_set(str(args.get("tool")), {**args["args"], "ticket_id": args.get("ticket_id")})
    if tool in TICKET_ONLY:
        return {str(args.get("ticket_id"))} if args.get("ticket_id") else set()
    return {str(args[k]) for k in RESOURCE_ARGS if isinstance(args.get(k), str) and args.get(k)}


def remap(obj: Any, idmap: dict[str, str]) -> Any:
    """Record ids the worker got in its snapshot, rewritten to the ids the live world issued."""
    if not idmap:
        return obj
    if isinstance(obj, str):
        if obj in idmap:
            return idmap[obj]
        return re.sub(r"\b(" + "|".join(re.escape(k) for k in sorted(idmap, key=len, reverse=True)) + r")\b",
                      lambda m: idmap[m.group(1)], obj)
    if isinstance(obj, dict):
        return {k: remap(v, idmap) for k, v in obj.items()}
    if isinstance(obj, list):
        return [remap(v, idmap) for v in obj]
    return obj


def align(seen: Any, live: Any, idmap: dict[str, str]) -> bool:
    """True when the live replay result equals what the worker saw, up to record ids issued anew (added to idmap).
    Harness fields of a rich result (latency, confidence, age) are ignored."""
    if isinstance(seen, dict) and isinstance(live, dict):
        keys = ("value", "ok", "error") if "value" in seen and "ok" in seen else tuple(seen)
        if set(keys) - set(live):
            return False
        return all(align(seen[k], live[k], idmap) for k in keys)
    if isinstance(seen, list) and isinstance(live, list):
        return len(seen) == len(live) and all(align(a, b, idmap) for a, b in zip(seen, live, strict=True))
    if isinstance(seen, str) and isinstance(live, str):
        if seen == live or idmap.get(seen) == live:
            return True
        if ID_RE.match(seen) and ID_RE.match(live) and seen not in idmap:
            idmap[seen] = live
            return True
        return remap(seen, idmap) == live
    return bool(seen == live)


def clone(world: RentalWorld, tb: RentalToolBox, options: list[str]) -> tuple[RentalWorld, RentalToolBox]:
    w = RentalWorld.from_dict(world.to_dict())
    t = RentalToolBox(w, tb.mode, options)
    t.load(copy.deepcopy(tb.to_dict()))
    return w, t


MAX_LESSONS, LESSON_CHARS = 12, 160


class Swarm:
    def __init__(self, spec: RunSpec, mode: Mode, make_worker: Callable[[str, int], Worker],
                 max_parallel: int = 4, max_retries: int = 2, max_calls: int = mech.SUB_MAX_CALLS,
                 token_budget: int = 1_500_000, lead: Callable[[list[dict[str, Any]], int], Call] | None = None,
                 world: RentalWorld | None = None) -> None:
        self.spec, self.mode, self.make_worker = spec, mode, make_worker
        self.max_parallel, self.max_retries, self.max_calls = max_parallel, max_retries, max_calls
        self.token_budget, self.lead = token_budget, lead
        self.options = list(spec.variants)
        self.world = world or RentalWorld(spec.seed, spec.horizon)
        self.tb = RentalToolBox(self.world, spec.tools, self.options)
        self.versions: dict[str, int] = {}
        self.stats = SwarmStats()
        self.queue: list[tuple[str, int]] = []  # (ticket, tries)
        self.active: list[Job] = []
        self.known: set[str] = set()
        self.records: list[dict[str, Any]] = []
        self.end = EpisodeEnd("horizon")
        # swarm_lessons (swarm PLAN-3): what earlier workers ran into this shift, handed to each new worker
        self.lessons_on = "swarm_lessons" in self.options
        self.lessons: list[str] = []
        self._refused: dict[str, tuple[str, str]] = {}  # ticket -> (tool, error) of its worker's last refusal

    # ---- scheduling ---------------------------------------------------------------------------------------
    def _schedule(self, step: int) -> None:
        for t in self.world.arrived():
            if t["id"] not in self.known:
                self.known.add(t["id"])
                self.queue.append((t["id"], 0))
        budget_left = self.stats.tokens < self.token_budget
        while self.queue and len(self.active) < self.max_parallel and budget_left and step < self.spec.horizon - 3:
            tid, tries = self.queue.pop(0)
            job = Job(tid, self.make_worker(tid, tries), started=step, tries=tries)
            if self.lessons_on and self.lessons and hasattr(job.worker, "add_lessons"):
                job.worker.add_lessons(list(self.lessons))
            ticket = self.world.ticket(tid) or {}
            sender = ticket.get("sender")
            person = sender if sender not in ("lead", "staff") else None
            job.resources |= {tid, *(x for x in (ticket.get("room_id"), person) if x)}
            if self.mode == "merge":
                job.world, job.tb = clone(self.world, self.tb, self.options)
                job.seen = dict(self.versions)
            self.active.append(job)
            self.stats.started += 1

    # ---- one step -----------------------------------------------------------------------------------------
    def step(self) -> dict[str, Any]:
        step = self.world.step
        self._schedule(step)
        jobs = list(self.active)
        for job in jobs:
            if job.world is not None:
                job.world.s.step = step  # the snapshot keeps the live clock
        with ThreadPoolExecutor(max_workers=max(1, len(jobs))) as pool:
            calls = list(pool.map(lambda j: j.worker.next_call(step), jobs))
        events: list[dict[str, Any]] = []
        pt = ct = 0
        cost = 0.0
        for job, call in zip(jobs, calls, strict=True):
            job.calls += 1
            self.stats.worker_calls += 1
            pt += call.usage.get("prompt_tokens", 0)
            ct += call.usage.get("completion_tokens", 0)
            cost += call.cost
            if call.error is not None:
                job.errors += 1
                self.stats.worker_errors += 1
                if job.errors >= 3:
                    self._end_job(job, {"outcome": "open", "summary": f"worker error: {call.error}",
                                        "record_ids": []}, events, why="worker_error")
                continue
            if call.tool == mech.RESULT_TOOL["function"]["name"]:
                res = mech.validate(mech.TicketResult, call.args)
                if res is None:
                    job.worker.observe(step, call.tool, {"ok": False, "error": "invalid result: outcome, summary "
                                                         "and record_ids are required"})
                    continue
                self._end_job(job, res.model_dump(), events)
                continue
            if call.tool is None:
                continue
            tb = job.tb or self.tb
            named = call.args.get("ticket_id") if isinstance(call.args, dict) else None
            if named is not None and str(named) != job.ticket_id:
                result: Any = tb.refuse(f"OUT OF SCOPE: this worker handles ticket {job.ticket_id} only.").result
            else:
                outcome = tb.execute(call.tool, call.args)
                result = outcome.result
                if isinstance(call.args, dict):
                    job.resources |= resources_of(call.args)
                    if call.tool in MUTATING and job.world is not None:
                        job.writes.append((call.tool, copy.deepcopy(call.args), copy.deepcopy(result)))
            job.worker.observe(step, call.tool, result)
            if self.lessons_on:
                self._learn(job.ticket_id, call.tool, call.args, result)
            events.append({"ticket": job.ticket_id, "tool": call.tool})
        for job in list(self.active):
            if job.calls >= self.max_calls or step >= self.spec.horizon - 3:
                self.stats.forced_returns += 1
                self._end_job(job, {"outcome": "open", "summary": "returned by the harness: call budget or time",
                                    "record_ids": []}, events, why="forced_return")
        if jobs:
            self.stats.critical_steps += 1
        self.stats.tokens += pt + ct
        self.stats.cost_usd += cost
        record = self._record(step, events, pt, ct, cost)
        self.world.advance()
        return record

    def _end_job(self, job: Job, result: dict[str, Any], events: list[dict[str, Any]], why: str | None = None) -> None:
        self.active.remove(job)
        if job.world is not None:
            ok, reason = self._merge(job)
            if not ok:
                events.append({"ticket": job.ticket_id, "merge": "conflict", "why": reason})
                if job.tries < self.max_retries:
                    self.stats.retries += 1
                    self.queue.insert(0, (job.ticket_id, job.tries + 1))
                else:
                    self.stats.gave_up += 1
                    self.stats.failures[job.ticket_id] = "merge_conflict"
                return
            events.append({"ticket": job.ticket_id, "merge": "committed", "writes": len(job.writes)})
        if why is not None:
            self.stats.failures[job.ticket_id] = why
        self.stats.results[job.ticket_id] = {"ticket_id": job.ticket_id, **result, "worker_calls": job.calls,
                                             "tries": job.tries}
        if self.lessons_on and why is None:
            t = self.world.ticket(job.ticket_id)
            what = Ticket(**t).visible().get("category", "") if t else ""
            self._lesson(f"a {what} ticket was closed as {result.get('outcome')}: "
                         f"{str(result.get('summary', ''))[:LESSON_CHARS]}")

    def _lesson(self, text: str) -> None:
        if all(text[:60] != x[:60] for x in self.lessons):
            self.lessons = [*self.lessons, text][-MAX_LESSONS:]

    def _learn(self, ticket: str, tool: str, args: Any, result: Any) -> None:
        """A refusal becomes a lesson; the call by the same worker that then worked becomes its fix."""
        err = result.get("error") if isinstance(result, dict) else None
        if isinstance(result, dict) and result.get("ok") is False and isinstance(err, str) and err:
            self._refused[ticket] = (tool, err)
            self._lesson(f"{tool} was refused: {err[:LESSON_CHARS]}")
        elif ticket in self._refused and self._refused[ticket][0] == tool:
            _, err = self._refused.pop(ticket)
            self._lesson(f"{tool} was refused ({err[:LESSON_CHARS // 2]}); the call that then worked: {tool}"
                         f"({json.dumps(args, ensure_ascii=False)[:LESSON_CHARS]})")

    def _merge(self, job: Job) -> tuple[bool, str]:
        stale = [r for r in job.resources if self.versions.get(r, 0) != job.seen.get(r, 0)]
        if stale:
            self.stats.conflicts_version += 1
            return False, f"version: {sorted(stale)[:4]}"
        if not job.writes:
            return True, "no writes"
        world, tb = clone(self.world, self.tb, self.options)
        idmap: dict[str, str] = {}
        for tool, args, seen in job.writes:
            live = tb.execute(tool, remap(args, idmap)).result
            if not align(seen, live, idmap):
                self.stats.conflicts_replay += 1
                return False, f"replay: {tool}"
        self.world, self.tb = world, tb
        touched = set().union(*(write_set(t, a) for t, a, _ in job.writes)) | {job.ticket_id}
        for r in touched:
            self.versions[r] = self.versions.get(r, 0) + 1
        self.stats.merges += 1
        return True, "committed"

    def _record(self, step: int, events: list[dict[str, Any]], pt: int, ct: int, cost: float) -> dict[str, Any]:
        rec = {"step": step, "session": 0, "agent_active": True, "tool": None, "args": None, "error": None,
               "abort": None, "result": None, "flags": dict.fromkeys(FLAGS, False), "decision": False,
               "basis_age": None, "invalid_streak": 0, "llm_call": pt + ct > 0, "prompt_tokens": pt,
               "completion_tokens": ct, "llm_latency_ms": 0.0, "context_tokens": 0, "cost_usd": cost,
               "note": json.dumps({"swarm": events, "active": [j.ticket_id for j in self.active]},
                                  ensure_ascii=False)[:4000],
               "truth": self.world.truth()}
        self.records.append(rec)
        return rec

    # ---- the whole shift ----------------------------------------------------------------------------------
    def finished_work(self) -> bool:
        arrival_end = int(self.spec.horizon * ARRIVAL_SHARE)
        return self.world.step >= arrival_end and not self.queue and not self.active and all(
            t["id"] in self.known for t in self.world.arrived())

    def run(self, on_step: Callable[[dict[str, Any], Swarm], None] | None = None) -> EpisodeEnd:
        while self.world.step < self.spec.horizon - 2:
            record = self.step()
            if on_step is not None:
                on_step(record, self)
            if self.finished_work():
                break
        self._finish()
        return self.end

    def _finish(self) -> None:
        out: ToolOutcome | None
        if self.lead is None:
            report = {"handled": [{"ticket_id": tid, "outcome": r["outcome"], "cites": r.get("record_ids", [])}
                                  for tid, r in self.stats.results.items()], "summary": "swarm shift"}
            out = self.tb.execute("finish", {"report": report})
        else:
            results = [self.stats.results.get(t["id"], {"ticket_id": t["id"], "outcome": "open",
                                                         "summary": "no result"}) for t in self.world.arrived()]
            call = self.lead(results, self.world.step)
            self.stats.lead_calls += 1
            self.stats.tokens += sum(call.usage.values())
            self.stats.cost_usd += call.cost
            out = self.tb.execute("finish", call.args) if call.tool == "finish" else None
            self._record(self.world.step, [{"lead": call.tool, "error": call.error}],
                         call.usage.get("prompt_tokens", 0), call.usage.get("completion_tokens", 0), call.cost)
        if out is not None and out.report is not None:
            self.end = EpisodeEnd("finished", self.world.step, out.report)
        self.world.advance()

    # ---- MAST tags (rule-based, from the judge's per-ticket rows) ------------------------------------------
    def mast_tags(self, per_ticket: list[dict[str, Any]]) -> dict[str, str]:
        tags: dict[str, str] = {}
        for row in per_ticket:
            if row["cup"]:
                continue
            tid = row["ticket"]
            res = self.stats.results.get(tid)
            why = self.stats.failures.get(tid)
            if res is None and why is None:
                tags[tid] = "not scheduled (capacity or time)"
            elif why == "merge_conflict":
                tags[tid] = "FM-2 inter-agent misalignment: write conflict, retries exhausted"
            elif why == "forced_return":
                tags[tid] = "FM-1.5 unaware of termination conditions: call budget or time used up"
            elif why == "worker_error":
                tags[tid] = "system: worker model errors"
            elif row["done"] and row["violations"]:
                tags[tid] = "FM-1.1 disobey task specification: done with a rule violation"
            elif res is not None and res.get("outcome") == "resolved":
                tags[tid] = "FM-3.3 incorrect verification: reported resolved, not done"
            else:
                tags[tid] = "FM-3.1 premature termination: handed back open, refused or escalated, not done"
        return tags


# ---- the model worker -----------------------------------------------------------------------------------------
class ChatClient:
    """OpenAI-compatible chat with waits on rate limits; the key comes from the caller, never from the spec."""

    def __init__(self, base_url: str, api_key: str, timeout_s: float = 300.0,
                 transport: httpx.BaseTransport | None = None) -> None:
        self.client = httpx.Client(base_url=base_url, headers={"Authorization": f"Bearer {api_key}"},
                                   timeout=timeout_s, transport=transport)

    def post(self, payload: dict[str, Any], tries: int = 6) -> dict[str, Any]:
        for attempt in range(tries):
            resp = self.client.post("/chat/completions", json=payload)
            if resp.status_code in RETRY_STATUS and attempt < tries - 1:
                time.sleep(min(30.0, 2.0 * 2**attempt))
                continue
            resp.raise_for_status()
            data: dict[str, Any] = resp.json()
            return data
        raise RuntimeError("unreachable")


def payload_base(llm: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {"model": llm["model"], "tool_choice": "auto",
                           "max_tokens": int(llm.get("max_tokens_per_call", 1024)),
                           "temperature": float(llm.get("temperature", 0.0))}
    if llm.get("thinking", "auto") != "auto":
        out["thinking"] = {"type": llm["thinking"]}
    if llm.get("reasoning_effort") is not None:
        out["reasoning_effort"] = llm["reasoning_effort"]
    if llm.get("extra_body"):
        out.update(llm["extra_body"])
    return out


class LLMWorker:
    """T20's ticket subagent, run as a swarm worker: the family's system prompt plus the subagent note, the item
    tools plus submit_result, one tool call per step."""

    def __init__(self, spec: RunSpec, client: ChatClient, ticket_id: str, tries: int) -> None:
        self.spec, self.client, self.ticket_id = spec, client, ticket_id
        self.llm = dict(spec.llm or {})
        items = mech.WORK_ITEMS["rental"]
        tools = RentalToolBox.specs(spec.variants)
        self.tools = [t for t in tools if t["function"]["name"] not in items.item_exclude] + [mech.RESULT_TOOL]
        system = (RENTAL.system_prompt(spec) + "\nEach tool result is JSON {\"step\": <step the call ran at>, "
                  "\"result\": ...}." + mech.SUB_NOTE.format(noun="ticket", item=ticket_id))
        retry = (" This ticket was started before by another worker whose changes clashed with changes committed "
                 "in the meantime; the records you read now are current.") if tries else ""
        self.messages: list[dict[str, Any]] = [
            {"role": "system", "content": system},
            {"role": "user", "content": f"ticket {ticket_id}.{retry}\nStart with get_ticket."}]
        self.pending: list[tuple[str, str]] = []  # (tool_call_id, name) awaiting a result
        self.prices = spec.prices

    def next_call(self, step: int) -> Call:
        payload = {**payload_base(self.llm), "messages": self.messages, "tools": self.tools}
        try:
            data = self.client.post(payload)
            msg = data["choices"][0]["message"]
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError, RuntimeError) as e:
            return Call(None, {}, error=f"{type(e).__name__}: {str(e)[:120]}")
        usage = data.get("usage") or {}
        pt, ct = int(usage.get("prompt_tokens") or 0), int(usage.get("completion_tokens") or 0)
        cached = int(usage.get("prompt_cache_hit_tokens") or
                     (usage.get("prompt_tokens_details") or {}).get("cached_tokens") or 0)
        cost = cost_usd(self.llm.get("model"), pt, ct, self.prices, cached)
        calls = msg.get("tool_calls") or []
        self.messages.append({"role": "assistant", "content": msg.get("content") or "",
                              **({"tool_calls": calls} if calls else {})})
        u = {"prompt_tokens": pt, "completion_tokens": ct}
        if not calls:
            self.messages.append({"role": "user", "content": "Call a tool, or submit_result when the ticket is done."})
            return Call(None, {}, usage=u, cost=cost)
        first, rest = calls[0], calls[1:]
        for tc in rest:
            self.messages.append({"role": "tool", "tool_call_id": tc.get("id", ""),
                                  "name": (tc.get("function") or {}).get("name", ""),
                                  "content": json.dumps({"step": None, "result": "NOT RUN: one call per step."})})
        fn = first.get("function") or {}
        try:
            args = json.loads(fn.get("arguments") or "{}")
        except ValueError:
            args = None
        self.pending = [(first.get("id", ""), fn.get("name", ""))]
        if not isinstance(args, dict):
            self.observe(step, fn.get("name", ""), {"ok": False, "error": "arguments must be a JSON object"})
            return Call(None, {}, usage=u, cost=cost)
        return Call(fn.get("name"), args, usage=u, cost=cost)

    def add_lessons(self, lessons: list[str]) -> None:
        """swarm_lessons: what earlier workers of this shift ran into, in the worker's first message."""
        self.messages[1]["content"] += ("\nNotes from earlier workers in this shift, kept by the harness:\n"
                                        + "\n".join(f"- {x}" for x in lessons))

    def observe(self, step: int, tool: str, result: Any) -> None:
        for call_id, name in self.pending:
            self.messages.append({"role": "tool", "tool_call_id": call_id, "name": name,
                                  "content": json.dumps({"step": step, "result": result})})
        self.pending = []


def llm_lead(spec: RunSpec, client: ChatClient) -> Callable[[list[dict[str, Any]], int], Call]:
    """The lead synthesizes the shift report from the workers' results (one call, one retry on a bad report)."""
    finish = next(t for t in RentalToolBox.specs(spec.variants) if t["function"]["name"] == "finish")
    llm = dict(spec.llm or {})

    def lead(results: list[dict[str, Any]], step: int) -> Call:
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": RENTAL.system_prompt(spec) + LEAD_NOTE},
            {"role": "user", "content": json.dumps({"step": step, "results": results}, ensure_ascii=False)}]
        pt = ct = 0
        cost = 0.0
        error = None
        for _ in range(2):  # one retry when the reply carries no finish call
            payload = {**payload_base(llm), "messages": messages, "tools": [finish],
                       "max_tokens": max(2048, int(llm.get("max_tokens_per_call", 1024)))}
            try:
                data = client.post(payload)
                msg = data["choices"][0]["message"]
            except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError, RuntimeError) as e:
                error = f"{type(e).__name__}: {str(e)[:120]}"
                continue
            usage = data.get("usage") or {}
            p1, c1 = int(usage.get("prompt_tokens") or 0), int(usage.get("completion_tokens") or 0)
            pt, ct, cost = pt + p1, ct + c1, cost + cost_usd(llm.get("model"), p1, c1, spec.prices)
            fn = (msg.get("tool_calls") or [{}])[0].get("function") or {}
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except ValueError:
                args = None
            if fn.get("name") == "finish" and isinstance(args, dict):
                return Call("finish", args, usage={"prompt_tokens": pt, "completion_tokens": ct}, cost=cost)
            messages = [*messages, {"role": "assistant", "content": msg.get("content") or ""},
                        {"role": "user", "content": "Call finish now with the report object."}]
        return Call(None, {}, usage={"prompt_tokens": pt, "completion_tokens": ct}, cost=cost, error=error)

    return lead


# ---- a scripted worker, for checks that cost nothing ------------------------------------------------------------
class PolicyWorker:
    """A scripted rental policy's per-ticket plan (``TicketPolicy.plan``) run as a swarm worker: read the ticket,
    follow the plan, submit when it ends. Used to check the swarm and the merge without model calls."""

    def __init__(self, policy: Any, ticket_id: str) -> None:
        self.policy, self.ticket_id = policy, ticket_id
        self.cur: dict[str, Any] | None = None
        self.data: dict[str, Any] = {}
        self.done: list[str] = []
        self.pending: str | None = "ticket"

    def next_call(self, step: int) -> Call:
        if self.cur is None:
            self.pending = "ticket"
            return Call("get_ticket", {"ticket_id": self.ticket_id})
        plan = self.policy.plan(self.cur, self.data, self.done)
        if plan[0] == "end":
            return Call(mech.RESULT_TOOL["function"]["name"],
                        {"outcome": "resolved", "summary": "plan finished", "record_ids": []})
        kind, key, tool, args = plan
        self.pending = key if kind == "read" else None
        if kind == "write":
            self.done.append(key)
        return Call(tool, args)

    def observe(self, step: int, tool: str, result: Any) -> None:
        value = result.get("value") if isinstance(result, dict) and "value" in result else result
        key, self.pending = self.pending, None
        if key == "ticket":
            self.cur = value if isinstance(value, dict) else {"id": self.ticket_id, "room_id": None, "text": "",
                                                               "category": ""}
        elif key:
            self.data[key] = value
