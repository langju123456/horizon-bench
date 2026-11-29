"""The T14 rental ticket as a Temporal workflow.

Workflow code must be deterministic: Temporal rebuilds a workflow after a crash by replaying its history through
this code, so it may only decide from activity results and signals, never from a clock, randomness or I/O. That is
why the model's decision is an activity (its answer is recorded in the history, not recomputed) and why this module
imports nothing from horizon_bench. A deploy that changes this code while tickets are in flight has to be guarded
with `workflow.patched(...)` or Worker Versioning, or the replay of an old ticket breaks.

An approval is a signal: the workflow waits on a condition, which holds no worker and no activity slot; the wait
survives worker restarts because the history, not the worker, holds it.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from temporalio import workflow
from temporalio.common import RetryPolicy
from temporalio.exceptions import ApplicationError

HARNESS_VERSION = "rental-careful-v1"
MAX_STEPS = 40
MODEL_RETRY = RetryPolicy(initial_interval=timedelta(milliseconds=200), backoff_coefficient=2.0,
                          maximum_interval=timedelta(seconds=5), maximum_attempts=0)
TOOL_RETRY = RetryPolicy(initial_interval=timedelta(milliseconds=200), backoff_coefficient=2.0,
                         maximum_interval=timedelta(seconds=2), maximum_attempts=0)
MODEL_TIMEOUT = timedelta(seconds=2)  # scaled: the fake model's p99 is under 0.4 s
TOOL_TIMEOUT = timedelta(seconds=2)


@workflow.defn(name="RentalTicket")
class RentalTicket:
    def __init__(self) -> None:
        self.decision: str | None = None

    @workflow.signal
    def approve(self, decision: str) -> None:
        self.decision = decision

    @workflow.run
    async def run(self, task: dict[str, Any]) -> dict[str, Any]:
        tid = task["task_id"]
        data: dict[str, Any] = {}
        done: list[str] = []
        effects: list[str] = []
        for step in range(MAX_STEPS):
            action = await workflow.execute_activity(
                "model_step", {"task": task, "data": data, "done": done, "step": step},
                start_to_close_timeout=MODEL_TIMEOUT, retry_policy=MODEL_RETRY)
            if action["kind"] == "end":
                return {"task_id": tid, "effects": effects, "harness": HARNESS_VERSION, "steps": step}
            tool, args = action["tool"], action["args"]
            if action["kind"] == "read":
                data[action["key"]] = await workflow.execute_activity(
                    "tool_read", {"task": task, "tool": tool, "args": args, "step": step},
                    start_to_close_timeout=TOOL_TIMEOUT, retry_policy=TOOL_RETRY)
                continue
            if tool == "request_approval":
                await workflow.execute_activity("ask_approval", {"task_id": tid, "step": step},
                                                start_to_close_timeout=TOOL_TIMEOUT, retry_policy=TOOL_RETRY)
                await workflow.wait_condition(lambda: self.decision is not None)
                if self.decision != "approve":
                    done.append(action["key"])
                    continue
                tool, args = args["tool"], {"ticket_id": args.get("ticket_id"), **args["args"]}
            await workflow.execute_activity(
                "send_effect", {"task_id": tid, "step": step, "tool": tool, "args": args, "key": f"{tid}:{step}:0"},
                start_to_close_timeout=TOOL_TIMEOUT, retry_policy=TOOL_RETRY)
            effects.append(f"{step}:{tool}")
            done.append(action["key"])
        raise ApplicationError(f"{tid} did not end in {MAX_STEPS} steps", non_retryable=True)
