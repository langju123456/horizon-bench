"""The rental loop as a LangGraph StateGraph: model -> (approval) -> tool -> model ... -> END.

Every node returns only the state it changed; LangGraph writes a checkpoint at each super-step (with
``durability="sync"`` before the next step starts) to Postgres through ``PostgresSaver``. On a crash, invoking the
same thread with ``None`` resumes from the last checkpoint and re-runs the node that was in flight from its start,
so a side effect inside that node runs again: the idempotency key is what makes it count once.
"""

from __future__ import annotations

import os
import random
import time
import uuid
from typing import Any, TypedDict

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, StateGraph
from langgraph.types import RetryPolicy, interrupt

from horizon_bench.runtime_langgraph import queue
from horizon_bench.runtime_langgraph.workload import (
    APPROVAL_TOOL,
    CLIENT_TIMEOUT_S,
    SIDE_EFFECT_TOOLS,
    ModelTimeout,
    RateLimited,
    decide,
    execute,
    latency,
)


class State(TypedDict, total=False):
    task_id: str
    seed: int
    step: int
    world: dict[str, Any]
    toolbox: dict[str, Any]
    policy: dict[str, Any]
    last_result: Any
    warnings: list[str]
    action: dict[str, Any] | None
    decision: str | None
    done: bool
    report: dict[str, Any] | None


class LeaseLost(Exception):
    """Our fencing token is no longer the task's: another worker owns it now. Not retried."""


class Runtime:
    """What the nodes reach outside the graph state: the database (sink, faults), the fault settings and the
    current claim. Passed in ``config["configurable"]["rt"]``; it is not part of the checkpointed state."""

    def __init__(self, dsn: str, worker: str, crash_prob: float = 0.0, fence_check: bool = True,
                 idem_key: bool = True) -> None:
        self.conn = queue.connect(dsn)
        self.worker, self.crash_prob, self.fence_check = worker, crash_prob, fence_check
        # off only for the F3 control: each delivery gets a fresh key, so the receiver cannot tell a resend
        self.idem_key = idem_key
        self.claim: queue.Claim | None = None
        self.attempts: dict[tuple[str, int], int] = {}

    def guard(self) -> None:
        """Ours, not LangGraph's: refuse to send a side effect once another worker holds the task. Narrows the
        zombie window to this check; LangGraph's own checkpoint writes are not fenced."""
        if self.fence_check and self.claim is not None and not queue.token_current(self.conn, self.claim):
            raise LeaseLost(self.claim.task_id)


def _rt(config: RunnableConfig) -> Runtime:
    rt: Runtime = config["configurable"]["rt"]
    return rt


def model_node(state: State, config: RunnableConfig) -> dict[str, Any]:
    rt = _rt(config)
    key = (state["task_id"], int(state["step"]))
    rt.attempts[key] = attempt = rt.attempts.get(key, 0) + 1
    if queue.storm_active(rt.conn):  # F4: the provider throttles us or stops answering
        if attempt % 2:
            queue.event(rt.conn, "429", state["task_id"], rt.worker)
            raise RateLimited(f"429 at step {state['step']}")
        queue.event(rt.conn, "timeout", state["task_id"], rt.worker)
        time.sleep(CLIENT_TIMEOUT_S)
        raise ModelTimeout(f"no answer in {CLIENT_TIMEOUT_S} s at step {state['step']}")
    time.sleep(latency(state["task_id"], int(state["step"]), attempt))
    return decide(dict(state))


def approval_node(state: State) -> dict[str, Any]:
    # no side effect before interrupt(): on resume LangGraph re-runs this node from its first line
    decision = interrupt({"task_id": state["task_id"], "action": state["action"]})
    return {"decision": str(decision)}


def tool_node(state: State, config: RunnableConfig) -> dict[str, Any]:
    rt = _rt(config)
    update, out = execute(dict(state), state.get("decision"))
    if out["tool"] in SIDE_EFFECT_TOOLS and out["ok"]:
        key = f"{state['task_id']}:{out['step']}:{out['tool']}"
        rt.guard()
        sent = key if rt.idem_key else f"{key}:{uuid.uuid4().hex[:8]}"
        queue.deliver(rt.conn, sent, state["task_id"], rt.worker, logical=key)
        # F3: die after the effect left the system and before LangGraph writes this step's checkpoint
        if rt.crash_prob and _draw(key) < rt.crash_prob and queue.crash_once(rt.conn, key, rt.worker):
            os._exit(137)
    return update


def _draw(key: str) -> float:
    return random.Random(key).random()


def _after_model(state: State) -> str:
    action = state.get("action") or {}
    return "approval" if action.get("tool") == APPROVAL_TOOL else "tool"


def _after_tool(state: State) -> str:
    return END if state.get("done") else "model"


RETRY_429 = RetryPolicy(initial_interval=0.2, backoff_factor=2.0, max_interval=2.0, max_attempts=8, jitter=True,
                        retry_on=(RateLimited, ModelTimeout))


def build() -> StateGraph[Any]:
    g: StateGraph[Any] = StateGraph(State)
    g.add_node("model", model_node, retry_policy=RETRY_429)
    g.add_node("approval", approval_node)
    g.add_node("tool", tool_node)
    g.set_entry_point("model")
    g.add_conditional_edges("model", _after_model, {"approval": "approval", "tool": "tool"})
    g.add_edge("approval", "tool")
    g.add_conditional_edges("tool", _after_tool, {END: END, "model": "model"})
    return g
