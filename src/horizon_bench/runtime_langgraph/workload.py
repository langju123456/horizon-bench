"""The T14 rental workload for backend C: one task = a short rental shift run by the scripted careful policy.

The careful policy (T18) is the "model": it decides the next tool call from what the tools returned. A fake model
step wraps it with latency drawn from the measured DeepSeek Flash distribution (median about 1.1 s, scaled 10x
down) and can be told to answer 429. Side-effecting tool calls are delivered to a sink with an idempotency key
(task, step, call), so a delivery repeated after a crash is counted, not guessed.

Deviation from the plan, stated: a task here is one short shift (horizon 20, two to four tickets) rather than one
ticket, because the T18 world and policy are built around a shift; per-task numbers are per shift.
"""

from __future__ import annotations

import math
import random
from typing import Any

from horizon_bench.agents.base import Observation
from horizon_bench.env.rental_policies import CarefulPolicy
from horizon_bench.env.rental_tools import RentalToolBox
from horizon_bench.env.rental_world import RentalWorld
from horizon_bench.spec import RunSpec, make_run_id

HORIZON = 20
VARIANTS = ("rules_code",)  # T18: the rules are checked in code before every action
LATENCY_MEDIAN_S = 0.11  # Flash median 1.1 s per call (T18 runs), scaled 10x down for test time
LATENCY_SIGMA = 0.35  # lognormal spread: most calls between about 0.6x and 1.8x the median, as measured
# tool calls whose effect leaves the system (a message, a booking, a door code, an order, a draft for a human)
SIDE_EFFECT_TOOLS = ("reply", "answer", "schedule_viewing", "issue_door_code", "create_work_order",
                     "send_payment_reminder", "send_contract", "draft_deposit_settlement", "escalate")
APPROVAL_TOOL = "request_approval"


class RateLimited(Exception):
    """The fake model answered HTTP 429."""


class ModelTimeout(Exception):
    """The fake model did not answer within the client timeout."""


CLIENT_TIMEOUT_S = 0.5  # how long a call waits for a model that does not answer (storm, F4)


def spec_for(seed: int) -> RunSpec:
    return RunSpec(run_id=make_run_id("t14-lg", "careful", "rich", HORIZON, "dev", seed), batch="t14-lg",
                   policy="careful", tools="rich", horizon=HORIZON, seed=seed, split="dev", seed_index=seed,
                   family="rental", variants=list(VARIANTS))


def initial_state(task_id: str, seed: int) -> dict[str, Any]:
    world = RentalWorld(seed, HORIZON)
    box = RentalToolBox(world, "rich", VARIANTS)
    policy = CarefulPolicy(spec_for(seed))
    policy.start_session(0, 0)
    return {"task_id": task_id, "seed": seed, "step": 0, "world": world.to_dict(), "toolbox": box.to_dict(),
            "policy": policy.get_state(), "last_result": None, "warnings": [], "action": None, "decision": None,
            "done": False, "report": None}


def latency(task_id: str, step: int, attempt: int) -> float:
    rng = random.Random(f"{task_id}:{step}:{attempt}")
    return LATENCY_MEDIAN_S * math.exp(rng.gauss(0.0, LATENCY_SIGMA))


def decide(state: dict[str, Any]) -> dict[str, Any]:
    """The careful policy's next action, from its saved memory and the last tool result."""
    policy = CarefulPolicy(spec_for(int(state["seed"])))
    policy.set_state(state["policy"])
    a = policy.act(Observation(int(state["step"]), 0, state["last_result"], list(state["warnings"]), {}))
    return {"policy": policy.get_state(), "action": {"tool": a.tool, "args": a.args}}


def execute(state: dict[str, Any], decision: str | None) -> tuple[dict[str, Any], dict[str, Any]]:
    """Run the action against the world; returns (state update, the tool's outcome as a dict)."""
    world = RentalWorld.from_dict(state["world"])
    box = RentalToolBox(world, "rich", VARIANTS)
    box.load(state["toolbox"])
    tool, args = state["action"]["tool"], state["action"]["args"]
    if tool == APPROVAL_TOOL and decision == "reject":
        out = box.refuse("REJECTED by a human approver")
    elif tool is None:
        out = None
    else:
        out = box.execute(tool, args)
    step = int(state["step"])
    warnings = box.notices(step)
    world.advance()
    result = out.result if out is not None else None
    report = out.report if out is not None else None
    update = {"world": world.to_dict(), "toolbox": box.to_dict(), "last_result": result, "warnings": warnings,
              "step": world.step, "decision": None, "report": report,
              "done": report is not None or world.step >= HORIZON}
    ok = isinstance(result, dict) and result.get("ok") is not False
    return update, {"tool": tool, "ok": ok, "step": step}
