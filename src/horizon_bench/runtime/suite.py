"""The fault suite of reports/t14-runtime/PLAN.md, written against a small Backend interface so the Temporal spike
(backend B) runs the same faults and is measured the same way.

A Backend runs real worker processes against shared fake services (``fakesvc``): the suite starts N tasks, kills,
pauses or resumes workers, waits, and reads three things back: every task's state, the sink's delivery counts, and
the backend's own evidence (stale writes refused, when each task saved each step and by whom).
"""

from __future__ import annotations

import os
import random
import signal
import statistics
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

import httpx

from horizon_bench.spec import RunSpec, make_run_id

TENANTS = ("org_a", "org_b", "org_c")
TERMINAL = ("done", "failed", "cancelled")


class Backend(Protocol):
    """What the suite needs from a backend (A: own runtime on Postgres; B: Temporal)."""

    name: str

    def setup(self) -> None: ...                              # fresh state: tables / namespace, fake services reset
    def create_tasks(self, n: int, scenario: str, seed0: int) -> list[str]: ...
    def start_worker(self, name: str, env: dict[str, str] | None = None) -> subprocess.Popen[bytes]: ...
    def start_sender(self, name: str, env: dict[str, str] | None = None) -> subprocess.Popen[bytes] | None: ...
    def states(self) -> dict[str, str]: ...                   # task_id -> status (done when finished)
    def held_by(self, worker: str) -> list[str]: ...          # tasks a worker currently holds
    def step_saves(self) -> list[tuple[str, int, str, float]]: ...  # (task, step, worker, unix time saved)
    def stale_writes(self) -> int: ...
    def approve_pending(self) -> int: ...
    def drop_connections(self) -> None: ...
    def teardown(self) -> None: ...


def rental_spec(task_id: str, seed: int, horizon: int = 16) -> RunSpec:
    return RunSpec(run_id=task_id, batch="t14", family="rental", policy="careful", tools="rich", horizon=horizon,
                   seed=seed, split="dev", seed_index=seed)


def reactor_spec(task_id: str, seed: int, horizon: int = 30) -> RunSpec:
    return RunSpec(run_id=task_id, batch="t14", family="reactor", policy="pid", tools="rich", horizon=horizon,
                   seed=seed, split="dev", seed_index=seed, variants=["offload"])


def task_id(scenario: str, seed: int) -> str:
    return make_run_id("t14", scenario, "rich", 0, "dev", seed)


# ---- fake services ---------------------------------------------------------------------------
class FakeServices:
    def __init__(self, port: int, scale: float = 10.0) -> None:
        self.url = f"http://127.0.0.1:{port}"
        self.proc = subprocess.Popen([sys.executable, "-m", "horizon_bench.runtime.fakesvc", "--port", str(port),
                                      "--scale", str(scale)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                httpx.get(self.url + "/stats", timeout=0.5)
                return
            except httpx.HTTPError:
                time.sleep(0.05)
        raise RuntimeError("fake services did not start")

    def reset(self) -> None:
        httpx.post(self.url + "/reset", timeout=5)

    def control(self, mode: str, seconds: float) -> None:
        httpx.post(self.url + "/control", json={"mode": mode, "seconds": seconds}, timeout=5)

    def stats(self) -> dict[str, Any]:
        return httpx.get(self.url + "/stats", timeout=5).json()

    def stop(self) -> None:
        self.proc.terminate()


# ---- one fault run ---------------------------------------------------------------------------
@dataclass
class Result:
    fault: str
    stage: str
    tasks: int
    done: int = 0
    lost: int = 0
    failed: int = 0
    deliveries: int = 0
    effects: int = 0
    duplicate_deliveries: int = 0
    logical_duplicates: int = 0
    stale_writes: int = 0
    injections: int = 0
    resume_s: list[float] = field(default_factory=list)
    wall_s: float = 0.0
    task_latency_s: float = 0.0
    note: str = ""

    @property
    def passed(self) -> bool:
        return self.lost == 0 and self.logical_duplicates == 0 and self.failed == 0

    def row(self) -> dict[str, Any]:
        r = sorted(self.resume_s)
        def p(q: float) -> float | None:
            return (round(r[min(len(r) - 1, int(q * len(r)))], 2) if r else None)
        return {"fault": self.fault, "stage": self.stage, "tasks": self.tasks, "done": self.done, "lost": self.lost,
                "failed": self.failed, "injections": self.injections, "effects": self.effects,
                "duplicate deliveries (same key)": self.duplicate_deliveries,
                "logical duplicates": self.logical_duplicates, "stale writes refused": self.stale_writes,
                "resume p50 s": p(0.5), "resume p95 s": p(0.95), "throughput tasks/s":
                round(self.tasks / self.wall_s, 2) if self.wall_s else None,
                "mean task latency s": round(self.task_latency_s, 2), "pass": self.passed, "note": self.note}


class Suite:
    def __init__(self, backend: Backend, svc: FakeServices, workers: int = 4, lease_s: float = 3.0,
                 timeout_s: float = 300.0) -> None:
        self.b, self.svc, self.n_workers, self.lease, self.timeout = backend, svc, workers, lease_s, timeout_s

    def _start(self, worker_env: dict[str, str] | None = None, sender_env: dict[str, str] | None = None
               ) -> tuple[list[subprocess.Popen[bytes]], subprocess.Popen[bytes] | None]:
        ws = [self.b.start_worker(f"w{i}", worker_env) for i in range(self.n_workers)]
        return ws, self.b.start_sender("s0", sender_env)

    def _wait(self, n: int, poll: float = 0.25, during: Any = None, approve: bool = True) -> float:
        """Until n tasks end. approve: a prompt human decides every pending approval at each poll (F6 does not)."""
        t0 = time.time()
        while time.time() - t0 < self.timeout:
            if approve:
                self.b.approve_pending()
            st = self.b.states()
            if during is not None:
                during(time.time() - t0)
            if sum(1 for s in st.values() if s in TERMINAL) >= n:
                return time.time() - t0
            time.sleep(poll)
        return time.time() - t0

    def _drain_outbox(self, seconds: float = 3.0) -> None:
        time.sleep(seconds)

    def _finish(self, res: Result, ws: list[subprocess.Popen[bytes]], sender: subprocess.Popen[bytes] | None,
                t0: float, ids: list[str]) -> Result:
        res.wall_s = time.time() - t0
        self._drain_outbox()
        for p in [*ws, *([sender] if sender else [])]:
            if p.poll() is None:
                p.send_signal(signal.SIGCONT)
                p.terminate()
        for p in [*ws, *([sender] if sender else [])]:
            try:
                p.wait(5)
            except subprocess.TimeoutExpired:
                p.kill()
        st = self.b.states()
        res.done = sum(1 for t in ids if st.get(t) == "done")
        res.failed = sum(1 for t in ids if st.get(t) == "failed")
        res.lost = len(ids) - res.done - res.failed
        s = self.svc.stats()
        res.deliveries, res.effects = s["deliveries"], s["effects"]
        res.duplicate_deliveries, res.logical_duplicates = s["duplicate_deliveries"], s["logical_duplicates"]
        res.stale_writes = self.b.stale_writes()
        lat = getattr(self.b, "task_latencies", None)
        if callable(lat):
            vals = lat()
            res.task_latency_s = statistics.mean(vals) if vals else 0.0
        return res

    def _resume_times(self, kills: list[tuple[str, float, list[str]]]) -> list[float]:
        """For each kill (worker, time, tasks it held): seconds until another worker saved a step of each task."""
        saves = self.b.step_saves()
        out = []
        for worker, at, held in kills:
            for t in held:
                after = [ts for (task, _, w, ts) in saves if task == t and w != worker and ts > at]
                if after:
                    out.append(min(after) - at)
        return out

    # ---- the faults ------------------------------------------------------------------------
    def baseline(self, n: int, seed0: int = 0) -> Result:
        self.b.setup()
        ids = self.b.create_tasks(n, "rental", seed0)
        t0 = time.time()
        ws, sender = self._start()
        self._wait(n)
        return self._finish(Result("F0 no fault", "v1", n), ws, sender, t0, ids)

    def f1_kill(self, n: int, kills: int = 8, every_s: float = 1.5, seed0: int = 1000) -> Result:
        self.b.setup()
        ids = self.b.create_tasks(n, "rental", seed0)
        t0 = time.time()
        ws, sender = self._start()
        rng = random.Random(seed0)
        log: list[tuple[str, float, list[str]]] = []
        state: dict[str, float] = {"next": every_s, "k": 0}

        def during(elapsed: float) -> None:
            if state["k"] < kills and elapsed >= state["next"]:
                i = rng.randrange(len(ws))
                name = f"w{i}"
                held = self.b.held_by(name)
                ws[i].send_signal(signal.SIGKILL)
                log.append((name, time.time(), held))
                ws[i].wait()
                ws[i] = self.b.start_worker(name)  # a replacement with the same name, as a restarted pod
                state["k"] += 1
                state["next"] += every_s

        self._wait(n, during=during)
        res = self._finish(Result("F1 kill -9 a worker", "v1", n, injections=int(state["k"])), ws, sender, t0, ids)
        res.resume_s = self._resume_times(log)
        return res

    def f2_zombie(self, n: int, pauses: int = 4, seed0: int = 2000) -> Result:
        self.b.setup()
        ids = self.b.create_tasks(n, "rental", seed0)
        t0 = time.time()
        ws, sender = self._start()
        log: list[tuple[str, float, list[str]]] = []
        state: dict[str, float] = {"k": 0, "next": 1.0}

        def during(elapsed: float) -> None:
            if state["k"] < pauses and elapsed >= state["next"]:
                i = int(state["k"]) % len(ws)
                name = f"w{i}"
                held = self.b.held_by(name)
                ws[i].send_signal(signal.SIGSTOP)
                log.append((name, time.time(), held))
                time.sleep(self.lease * 2)  # past the lease: another worker takes the task over
                ws[i].send_signal(signal.SIGCONT)  # the zombie wakes up and tries to write
                state["k"] += 1
                state["next"] = elapsed + self.lease * 2 + 1.0

        self._wait(n, during=during)
        res = self._finish(Result("F2 zombie (SIGSTOP past the lease)", "v1", n, injections=int(state["k"])), ws,
                           sender,
                           t0, ids)
        res.resume_s = self._resume_times(log)
        return res

    def f3_crash_after_send(self, n: int, crashes: int = 3, seed0: int = 3000, mode: str = "outbox") -> Result:
        """outbox: the sender dies after posting, before marking sent (redelivered with the same key).
        direct (control arm): the worker sends inline with a fresh key and dies before the step commits."""
        self.b.setup()
        ids = self.b.create_tasks(n, "rental", seed0)
        t0 = time.time()
        if mode == "outbox":
            ws, sender = self._start(sender_env={"HB_RT_SENDER_CRASH_AFTER_POST": "7"})
            k = 0

            def during(elapsed: float) -> None:
                nonlocal sender, k
                if sender is not None and sender.poll() is not None:  # it crashed: restart it
                    k += 1
                    env = {"HB_RT_SENDER_CRASH_AFTER_POST": "7"} if k < crashes else None
                    sender = self.b.start_sender(f"s{k}", env)

            self._wait(n, during=during)
            self._drain_outbox(2.0)
            during(0)
            res = self._finish(Result("F3 crash after send (outbox + key)", "v1", n, injections=k), ws, sender, t0,
                               ids)
            return res
        # control arm: direct sends, a worker crashes after sending at step 3 of the first tasks it runs
        env = {"HB_RT_SIDE_EFFECTS": "direct", "HB_RT_CRASH_AFTER_SEND": "3"}
        ws = [self.b.start_worker(f"w{i}", env) for i in range(self.n_workers)]
        k = 0

        def respawn(elapsed: float) -> None:
            nonlocal k
            for i, p in enumerate(ws):
                if p.poll() is not None:
                    k += 1
                    ws[i] = self.b.start_worker(f"w{i}", env if k < crashes else {"HB_RT_SIDE_EFFECTS": "direct"})

        self._wait(n, during=respawn)
        return self._finish(Result("F3 control: direct send, no key", "v1", n, injections=k,
                                   note="negative control"), ws, None, t0, ids)


def loc(paths: list[Path]) -> int:
    return sum(sum(1 for line in p.read_text().splitlines() if line.strip() and not line.strip().startswith("#"))
               for p in paths)


def env_with(extra: dict[str, str] | None) -> dict[str, str]:
    env = dict(os.environ)
    env.update(extra or {})
    return env
