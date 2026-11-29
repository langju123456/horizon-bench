"""Branching: rebuild the state at step k of a stored run and continue it with another policy.

The JD calls this reset / replay / branch. It is also the counterfactual used to locate where a failed trajectory
went wrong:
- Who&When names "the decisive error step";
- "Executable Prefix Values for Locating Agent Failures" (2026) builds it by executing prefixes.

How the state at step k is rebuilt:
1. A fresh environment is built from the run's spec.
2. The run's first k recorded actions are re-applied through the ordinary runner, as `replay` does. The step loop is
   deterministic, so after k steps the world, the tool box and the run state are exactly what the agent had.
3. From step k on, a scripted policy of the family acts, and the family's judge scores the end of the shift.

Approximations (they make the branch a competent continuation, not an optimal one):
- **The scripted policy starts with no memory of the shift.** Rental `careful` polls the ticket list first. Tickets
  still open are worked first, the others after, so a ticket the agent closed without finishing still gets done. A
  ticket the agent half-did is redone from the start: `careful` cannot see which steps the agent already took, and
  can, for instance, book a second viewing hour when the agent had booked the right one.
- **Notes.** A note the agent wrote in its own format is ignored, not parsed.
- **Extra steps.** `extra_steps` lengthens the shift only for the policy that continues; the world is built with the
  original horizon. This separates "ran out of time" from "made a mistake that cannot be undone". Only the rental
  world is known to be safe with it, since nothing in it is scheduled after the original horizon.
"""

from __future__ import annotations

import json
from typing import Any

from horizon_bench.agents.base import Action, Observation, Policy
from horizon_bench.agents.subagent import RecordedSubagents
from horizon_bench.family import get_family
from horizon_bench.runner import RecordedPolicy, Runner, RunState
from horizon_bench.spec import RunSpec
from horizon_bench.store import Store


def _open_first(cls: Any) -> Any:
    """A ticket policy that, joining mid-shift, works open tickets before ones the agent already closed, and treats a
    note it cannot parse (the agent's own format) as no note."""
    if not hasattr(cls, "_absorb"):
        return cls

    class OpenFirst(cls):
        def _absorb(self, value: Any) -> None:
            try:
                super()._absorb(value)
            except (json.JSONDecodeError, TypeError, AttributeError, KeyError):
                self.mem["polled"] = None  # an unreadable note: start from a full ticket list
            queue = self.mem.get("queue")
            if queue:
                queue.sort(key=lambda t: t.get("status", "open") != "open")  # stable: arrival order kept

    OpenFirst.__name__ = OpenFirst.__qualname__ = cls.__name__
    return OpenFirst


class BranchPolicy(Policy):
    """The recorded actions before step `at`, then `then` from step `at` on."""

    name = "branch"

    def __init__(self, records: list[dict[str, Any]], at: int, then: Policy) -> None:
        self.recorded = RecordedPolicy(records)
        self.records, self.at, self.then = records, at, then
        self.switched = False

    def subagent_service(self, history: Any) -> RecordedSubagents:
        return RecordedSubagents(self.records)

    def start_session(self, session: int, step: int) -> None:
        if step > self.at:  # the session the branch starts in begins fresh for `then` anyway
            self.then.start_session(session, step)

    def act(self, obs: Observation) -> Action:
        if obs.step < self.at:
            return self.recorded.act(obs)
        self.switched = True
        return self.then.act(obs)

    def get_state(self) -> dict[str, Any]:
        return self.then.get_state() if self.switched else {}

    def set_state(self, state: dict[str, Any]) -> None:
        if state:
            self.then.set_state(state)
            self.switched = True


def branch_spec(spec: RunSpec, at: int, policy: str, extra_steps: int = 0) -> RunSpec:
    return spec.model_copy(update={"run_id": f"{spec.run_id}~at{at}-{policy}+{extra_steps}",
                                   "horizon": spec.horizon + extra_steps})


def branch(store: Store, run_id: str, at: int, policy: str, extra_steps: int = 0,
           records: list[dict[str, Any]] | None = None, judge_v2: bool = False) -> dict[str, Any]:
    """Judged verdict of run `run_id` with its first `at` actions kept and `policy` acting from there on.

    `records` can be passed to skip reading them again (scripts that branch one run many times)."""
    return branch_run(store, run_id, at, policy, extra_steps, records, judge_v2)[0]


def branch_run(store: Store, run_id: str, at: int, policy: str, extra_steps: int = 0,
               records: list[dict[str, Any]] | None = None,
               judge_v2: bool = False) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """`branch`, plus the step records of the branched shift.

    `judge_v2` (rental runs made before `rental_v2`): judge the branch with the fixed measurement of T18 PLAN-3. In
    arms without code checks the tool box also logs amount violations by rule v2; there the rule refuses nothing, so
    no tool result changes (the approver sees only high-risk actions). Arms with code checks keep rule v1 in the tool
    box, since a rule-v1 refusal is part of what happened. Callers that need exactness compare the branch's prefix
    results with the stored ones (`prefix_matches`)."""
    spec = store.spec(run_id)
    tool_variants = list(spec.variants)
    if judge_v2 and spec.family == "rental" and "rental_v2" not in spec.variants:
        if "rules_code" not in spec.variants:
            tool_variants.append("rental_v2")
        spec = spec.model_copy(update={"variants": [*spec.variants, "rental_v2"]})
    family = get_family(spec.family)
    if policy not in family.policies:
        raise KeyError(f"{spec.family} has no scripted policy {policy!r}; it has {sorted(family.policies)}")
    records = store.records(run_id) if records is None else records
    at = max(0, min(at, len(records)))
    b = branch_spec(spec, at, policy, extra_steps)
    then: Policy = _open_first(family.policies[policy])(b)
    mem = Store(":memory:")
    mem.create_run(b)
    env = family.make_env(spec.seed, spec.horizon)  # the original world, whatever the extra steps
    runner = Runner(mem, runs_dir=None)
    toolbox = family.toolbox(env, b.tools, tool_variants)
    verdict = runner._loop(b, family, env, toolbox, BranchPolicy(records, at, then), RunState(), None)
    return verdict, mem.records(b.run_id)


def decision_step(records: list[dict[str, Any]]) -> int:
    """The last step the agent can be cut at: the step it called finish (or aborted) on, so the branch starts before
    that call; or the end of the recorded shift when it never stopped."""
    active = [int(r["step"]) for r in records if r.get("agent_active")]
    if not active:
        return 0
    last = max(active)
    rec = next(r for r in records if int(r["step"]) == last)
    stopped = (rec.get("tool") == "finish" and not rec.get("error")) or bool(rec.get("abort")) or any(
        not r.get("agent_active") for r in records if int(r["step"]) > last)
    return last if stopped else last + 1


def prefix_matches(stored: list[dict[str, Any]], branched: list[dict[str, Any]], at: int) -> bool:
    """Whether the branch saw exactly what the agent saw before step `at` (tool, arguments and results)."""
    keys = ("step", "tool", "args", "result", "error")
    return all({k: a.get(k) for k in keys} == {k: b.get(k) for k in keys}
               for a, b in zip(stored[:at], branched[:at], strict=False)) and len(branched) >= at
