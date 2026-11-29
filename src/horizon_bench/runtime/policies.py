"""The decision side of a runtime step: a fake model call in front of a scripted policy.

``FakeModelPolicy`` makes one call to the fake model service per step (its latency and failures are the thing under
test), then lets the wrapped scripted policy decide. Two outcomes leave the step unsaved and end the claim:

* ``ModelUnavailable`` (429 or a timeout): the worker puts the task back as ``waiting_retry`` with backoff;
* ``ParkForApproval``: the action needs a human and none has decided; the worker parks the task
  (``waiting_approval``) and frees itself. On the next claim the step runs again from the same snapshot, the
  scripted policy proposes the same action, and the decision in the approvals table lets it through.

Reactor tasks run with a per-step deadline instead (``deadline_s``): a late or failed model call does not stop the
task; the step falls back to a code default action (read the temperature) while the harness's own PI loop
(variant ``offload``, T10) keeps controlling the plant. The step is marked degraded.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

import httpx

from horizon_bench.agents.base import Action, Observation, Policy

APPROVAL_TOOLS = ("request_approval",)
DEFAULT_ACTION = Action("read_sensor", {"name": "temp"})


class ModelUnavailable(RuntimeError):
    pass


class ParkForApproval(RuntimeError):
    def __init__(self, step: int, action: Action) -> None:
        super().__init__(f"approval needed at step {step}")
        self.step, self.action = step, action


class FakeModelPolicy(Policy):
    def __init__(self, inner: Policy, model_url: str, timeout_s: float = 1.5,
                 approval: Callable[[int, Action], str | None] | None = None,
                 deadline_s: float | None = None) -> None:
        self.inner, self.url, self.timeout = inner, model_url.rstrip("/") + "/model", timeout_s
        self.approval, self.deadline = approval, deadline_s
        self.name = f"fake-model:{inner.name}"
        self.client = httpx.Client(timeout=deadline_s if deadline_s is not None else timeout_s)

    def start_session(self, session: int, step: int) -> None:
        self.inner.start_session(session, step)

    def _call(self, step: int) -> float:
        t0 = time.monotonic()
        try:
            r = self.client.post(self.url, json={"step": step})
        except httpx.TimeoutException as e:
            raise ModelUnavailable("timeout") from e
        except httpx.HTTPError as e:
            raise ModelUnavailable(f"transport: {e}") from e
        if r.status_code == 429:
            raise ModelUnavailable("429")
        if r.status_code != 200:
            raise ModelUnavailable(f"http {r.status_code}")
        return (time.monotonic() - t0) * 1000

    def act(self, obs: Observation) -> Action:
        try:
            ms = self._call(obs.step)
        except ModelUnavailable as e:
            if self.deadline is None:
                raise
            action = Action(DEFAULT_ACTION.tool, dict(DEFAULT_ACTION.args or {}))
            action.meta = {"note": f"degraded: model {e}; code default action, PI loop in control"}
            return action
        action = self.inner.act(obs)
        action.meta = {**action.meta, "latency_ms": ms}
        if self.approval is not None and action.tool in APPROVAL_TOOLS:
            decision = self.approval(obs.step, action)
            if decision is None:
                raise ParkForApproval(obs.step, action)
            action.meta["note"] = f"approval {decision}"
        return action

    def drain_events(self) -> list[dict[str, Any]]:
        return self.inner.drain_events()

    def get_state(self) -> dict[str, Any]:
        return self.inner.get_state()

    def set_state(self, state: dict[str, Any]) -> None:
        self.inner.set_state(state)
