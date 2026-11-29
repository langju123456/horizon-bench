"""The T14 workload, backend-neutral: rental tickets as tasks, the scripted `careful` policy as the model's decision,
read tools against a seeded world, a fake model latency drawn from the measured Flash distribution.

One task = one ticket (the production shape in the design doc, section 5). Tickets come from seeded rental worlds;
the world seed sets the tenant (three tenants: seed % 3). The decision for the next step is `CarefulPolicy.plan`
(a pure function of the ticket, what was read and what was written), standing in for the model: a real model's
answer is not reproducible, so every backend must record it rather than recompute it, and the fake does not change
that requirement. Writes are side effects: they never touch the world, they go to the sink with an idempotency key.
"""

from __future__ import annotations

import hashlib
import math
import random
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from horizon_bench.env.rental_policies import CarefulPolicy
from horizon_bench.env.rental_tools import RentalToolBox
from horizon_bench.env.rental_world import RentalWorld, Ticket

HORIZON = 60
TENANTS = 3
# Measured Flash call latency (T18 rental, one run): median about 1.1 s, most calls 0.7-2.5 s. Scaled down 10x so
# a fault run takes minutes, not hours; the fault windows (a 30 s 429 storm) are not scaled.
LATENCY_MEDIAN_S = 0.11
LATENCY_SIGMA = 0.38  # lognormal spread that puts 0.7-2.5 s (unscaled) inside about two sigma


@dataclass(frozen=True)
class Task:
    task_id: str
    tenant: str
    world_seed: int
    ticket: dict[str, Any]  # the visible ticket, as list_tickets shows it

    def to_dict(self) -> dict[str, Any]:
        return {"task_id": self.task_id, "tenant": self.tenant, "world_seed": self.world_seed, "ticket": self.ticket}


def tasks(n: int) -> list[Task]:
    """At least n tasks from consecutive world seeds, in a fixed order."""
    out: list[Task] = []
    seed = 0
    while len(out) < n:
        world = RentalWorld(seed, HORIZON)
        for t in world.s.tickets:
            visible = Ticket(**t).visible()
            out.append(Task(f"s{seed}-{visible['id']}", f"tenant{seed % TENANTS}", seed, visible))
        seed += 1
    return out[:n]


@lru_cache(maxsize=64)
def _toolbox(seed: int) -> RentalToolBox:
    world = RentalWorld(seed, HORIZON)
    world.s.step = HORIZON - 1  # every ticket has arrived; reads see the seeded records
    return RentalToolBox(world, "rich", ())


_POLICY = CarefulPolicy.__new__(CarefulPolicy)  # plan() reads no instance state


def decide(task: dict[str, Any], data: dict[str, Any], done: list[str]) -> dict[str, Any]:
    """The next action for a task: {"kind": "read"|"write"|"end", "key", "tool", "args"}."""
    step = _POLICY.plan(task["ticket"], data, done)
    if step[0] == "end":
        return {"kind": "end"}
    kind, key, tool, args = step
    return {"kind": kind, "key": key, "tool": tool, "args": args}


def read(task: dict[str, Any], tool: str, args: dict[str, Any]) -> Any:
    """A read tool against the task's seeded world; reads have no side effects."""
    out = _toolbox(int(task["world_seed"])).execute(tool, args)
    result = out.result
    return result.get("value") if isinstance(result, dict) and "value" in result else result


def latency(task_id: str, step: int, attempt: int) -> float:
    """Fake model latency in seconds, deterministic per (task, step, attempt)."""
    h = int(hashlib.sha256(f"{task_id}:{step}:{attempt}".encode()).hexdigest()[:12], 16)
    z = random.Random(h).gauss(0.0, 1.0)
    return LATENCY_MEDIAN_S * math.exp(LATENCY_SIGMA * z)


def idempotency_key(task_id: str, step: int, call: int = 0) -> str:
    """The plan's key for a side effect: (task, step, call)."""
    return f"{task_id}:{step}:{call}"


def expected_effects(task: dict[str, Any]) -> list[str]:
    """The side effects a correct, fault-free run of this task sends, as (step, tool) in order, approvals granted."""
    data: dict[str, Any] = {}
    done: list[str] = []
    effects: list[str] = []
    for step in range(40):
        action = decide(task, data, done)
        if action["kind"] == "end":
            return effects
        if action["kind"] == "read":
            data[action["key"]] = read(task, action["tool"], action["args"])
        else:
            tool = action["args"]["tool"] if action["tool"] == "request_approval" else action["tool"]
            effects.append(f"{step}:{tool}")
            done.append(action["key"])
    raise RuntimeError(f"{task['task_id']} did not end in 40 steps")
