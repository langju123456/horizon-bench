"""Temporal activities for the T14 rental workload: the fake model step, a read tool, a side effect, an approval ask.

Activities are where non-determinism and the outside world live in Temporal: their results are written into the
workflow's history, so a replay after a crash reuses them instead of calling again. An activity that is cut off
(its worker killed, paused past its timeout) is retried, so activities run at least once; that is why the side
effect asks the sink first and sends the plan's idempotency key (task, step, call), as D001's receipt experiment
did, rather than trusting "it only runs once".
"""

from __future__ import annotations

import asyncio
import hashlib
import os
import time
from datetime import timedelta
from typing import Any

import httpx
from temporalio import activity
from temporalio.exceptions import ApplicationError

from horizon_bench.runtime_temporal import workload


class Activities:
    def __init__(self, sink: str, worker: str) -> None:
        self.sink, self.worker = sink.rstrip("/"), worker
        self.http = httpx.AsyncClient(timeout=5.0)
        self._fault: dict[str, Any] = {}
        self._fault_at = 0.0

    async def _post(self, path: str, body: dict[str, Any]) -> Any:
        r = await self.http.post(self.sink + path, json=body)
        r.raise_for_status()
        return r.json()

    async def _progress(self, task_id: str, step: int, kind: str) -> None:
        await self._post("/progress", {"task_id": task_id, "step": step, "kind": kind, "worker": self.worker,
                                       "attempt": activity.info().attempt, "ts": time.time()})

    async def _faults(self) -> dict[str, Any]:
        if time.time() - self._fault_at > 0.2:
            self._fault = (await self.http.get(self.sink + "/fault")).json()
            self._fault_at = time.time()
        return self._fault

    @activity.defn(name="model_step")
    async def model_step(self, inp: dict[str, Any]) -> dict[str, Any]:
        task, step = inp["task"], int(inp["step"])
        await self._progress(task["task_id"], step, "model_start")
        fault = await self._faults()
        now = time.time()
        if now < float(fault.get("storm_until", 0)):
            raise ApplicationError("429 Too Many Requests (fake model)", type="RateLimited",
                                   next_retry_delay=timedelta(seconds=1))
        if now < float(fault.get("hang_until", 0)):
            await activity_sleep(30.0)  # past start_to_close: the server times the attempt out and retries it
        await activity_sleep(workload.latency(task["task_id"], step, activity.info().attempt))
        action = workload.decide(task, inp["data"], inp["done"])
        await self._progress(task["task_id"], step, "model_end")
        return action

    @activity.defn(name="tool_read")
    async def tool_read(self, inp: dict[str, Any]) -> Any:
        task, step = inp["task"], int(inp["step"])
        await self._progress(task["task_id"], step, "read_start")
        value = workload.read(task, inp["tool"], inp["args"])
        await self._progress(task["task_id"], step, "read_end")
        return value

    @activity.defn(name="send_effect")
    async def send_effect(self, inp: dict[str, Any]) -> dict[str, Any]:
        task_id, step, key = inp["task_id"], int(inp["step"]), inp["key"]
        await self._progress(task_id, step, "effect_start")
        fault = await self._faults()
        seen = {"delivered": False} if fault.get("skip_check") else (
            await self.http.get(self.sink + "/delivered", params={"key": key})).json()
        if seen["delivered"]:  # an earlier attempt sent it and died before Temporal heard back
            await self._progress(task_id, step, "effect_end")
            return {"applied": False, "already": True}
        out = await self._post("/deliver", {"key": key, "task_id": task_id, "tool": inp["tool"],
                                            "worker": self.worker})
        every = int(fault.get("crash_after_send_every", 0))
        if every and activity.info().attempt == 1 and hash_key(key) % every == 0:
            os._exit(137)  # F3: the effect is out, the completion never reaches Temporal
        await self._progress(task_id, step, "effect_end")
        return {"applied": bool(out["applied"]), "already": False}

    @activity.defn(name="ask_approval")
    async def ask_approval(self, inp: dict[str, Any]) -> None:
        await self._progress(inp["task_id"], int(inp["step"]), "approval_asked")

    def all(self) -> list[Any]:
        return [self.model_step, self.tool_read, self.send_effect, self.ask_approval]


async def activity_sleep(seconds: float) -> None:
    await asyncio.sleep(seconds)


def hash_key(key: str) -> int:
    return int(hashlib.sha256(key.encode()).hexdigest()[:8], 16)
