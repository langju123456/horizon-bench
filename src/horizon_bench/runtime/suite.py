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
    # optional: task_latencies() -> list[float] (created to finished, done tasks); rls_check() -> dict (F7, A only)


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
    resume_limit_s: float | None = None   # the plan: resume within 2x the lease (60 s with a 30 s lease)
    wall_s: float = 0.0
    task_latency_s: float = 0.0
    checks: dict[str, bool] = field(default_factory=dict)  # fault-specific conditions, each must hold
    detail: dict[str, Any] = field(default_factory=dict)   # evidence kept in the JSON, not the table
    note: str = ""
    control: bool = False                 # a negative control: it is meant to fail

    @property
    def resume_ok(self) -> bool:
        return self.resume_limit_s is None or not self.resume_s or max(self.resume_s) <= self.resume_limit_s

    @property
    def passed(self) -> bool:
        return (self.lost == 0 and self.logical_duplicates == 0 and self.failed == 0 and self.resume_ok
                and all(self.checks.values()))

    def row(self) -> dict[str, Any]:
        r = sorted(self.resume_s)
        def p(q: float) -> float | None:
            return (round(r[min(len(r) - 1, int(q * len(r)))], 2) if r else None)
        return {"fault": self.fault, "stage": self.stage, "tasks": self.tasks, "done": self.done, "lost": self.lost,
                "failed": self.failed, "injections": self.injections, "effects": self.effects,
                "duplicate deliveries (same key)": self.duplicate_deliveries,
                "logical duplicates": self.logical_duplicates, "stale writes refused": self.stale_writes,
                "resume p50 s": p(0.5), "resume p95 s": p(0.95),
                "resume max s": round(r[-1], 2) if r else None, "wall s": round(self.wall_s, 1),
                "throughput tasks/s":
                round(self.tasks / self.wall_s, 2) if self.wall_s else None,
                "mean task latency s": round(self.task_latency_s, 2),
                "checks": ", ".join(f"{k}: {'yes' if v else 'NO'}" for k, v in self.checks.items()),
                "pass": self.passed, "note": self.note}


class Suite:
    def __init__(self, backend: Backend, svc: FakeServices, workers: int = 4, lease_s: float = 3.0,
                 timeout_s: float = 300.0) -> None:
        self.b, self.svc, self.n_workers, self.lease, self.timeout = backend, svc, workers, lease_s, timeout_s
        self.fault_free_effects: int | None = None  # every fault reruns the fault-free task set (same seeds)
        self.fault_free_wall: float | None = None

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
        if self.fault_free_effects is not None and not res.control:
            res.checks["same effects as the fault-free run"] = res.effects == self.fault_free_effects
        return res

    def _workers_names(self) -> list[str]:
        return [f"w{i}" for i in range(self.n_workers)]

    def _resume_times(self, kills: list[tuple[str, float, list[str]]], res: Result | None = None) -> list[float]:
        """For each fault (worker, time, tasks it held): seconds until a step of each task was saved after it. The
        stopped or killed holder cannot save (killed, or refused by fencing), so the saver is the new holder. When a
        second fault hits the same task before it saved again (its new holder killed too), only the later fault is
        timed: the earlier one is counted as superseded, not as one long resume."""
        saves = self.b.step_saves()
        out = []
        hits: dict[str, list[float]] = {}
        for _, at, held in kills:
            for t in held:
                hits.setdefault(t, []).append(at)
        for worker, at, held in kills:
            for t in held:
                after = sorted((ts, w) for (task, _, w, ts) in saves if task == t and ts > at)
                if not after:
                    continue
                if any(at < other < after[0][0] for other in hits[t]):
                    if res is not None:
                        res.detail["superseded faults"] = res.detail.get("superseded faults", 0) + 1
                    continue
                out.append(after[0][0] - at)
                if res is not None:
                    res.detail.setdefault("resume", []).append(
                        {"fault_on": worker, "task": t, "s": round(after[0][0] - at, 2), "by": after[0][1]})
        return out

    # ---- the faults ------------------------------------------------------------------------
    def baseline(self, n: int, seed0: int = 0) -> Result:
        self.b.setup()
        ids = self.b.create_tasks(n, "rental", seed0)
        t0 = time.time()
        ws, sender = self._start()
        self._wait(n)
        res = self._finish(Result("F0 no fault", "v1", n), ws, sender, t0, ids)
        self.fault_free_effects, self.fault_free_wall = res.effects, res.wall_s
        return res

    def f1_kill(self, n: int, kills: int = 8, every_s: float = 1.5, seed0: int = 0) -> Result:
        self.b.setup()
        ids = self.b.create_tasks(n, "rental", seed0)
        t0 = time.time()
        ws, sender = self._start()
        rng = random.Random(1000 + seed0)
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
        res = self._finish(Result("F1 kill -9 a worker", "v1", n, injections=int(state["k"]),
                                  resume_limit_s=2 * self.lease), ws, sender, t0, ids)
        res.resume_s = self._resume_times(log, res)
        return res

    def f2_zombie(self, n: int, pauses: int = 8, seed0: int = 0) -> Result:
        """SIGSTOP a worker for twice the lease (another worker takes its task over), then SIGCONT it: the zombie
        wakes up mid-step and tries to write. The suite keeps polling (and approving) while the zombie sleeps."""
        self.b.setup()
        ids = self.b.create_tasks(n, "rental", seed0)
        t0 = time.time()
        ws, sender = self._start()
        log: list[tuple[str, float, list[str]]] = []
        state: dict[str, float] = {"k": 0, "next": 1.0, "wake": -1.0, "i": -1}

        def during(elapsed: float) -> None:
            if state["i"] >= 0 and elapsed >= state["wake"]:
                ws[int(state["i"])].send_signal(signal.SIGCONT)  # the zombie wakes up and tries to write
                state["i"], state["next"] = -1, elapsed + 1.0
            if state["i"] < 0 and state["k"] < pauses and elapsed >= state["next"]:
                i = int(state["k"]) % len(ws)
                name = f"w{i}"
                held = self.b.held_by(name)
                ws[i].send_signal(signal.SIGSTOP)
                log.append((name, time.time(), held))
                state["i"], state["wake"], state["k"] = i, elapsed + self.lease * 2, state["k"] + 1

        self._wait(n, during=during)
        res = self._finish(Result("F2 zombie (SIGSTOP past the lease)", "v1", n, injections=int(state["k"]),
                                  resume_limit_s=2 * self.lease), ws, sender, t0, ids)
        res.resume_s = self._resume_times(log, res)
        return res

    def f3_crash_after_send(self, n: int, crashes: int = 3, seed0: int = 0, mode: str = "outbox") -> Result:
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
                                   note="negative control: meant to fail", control=True), ws, None, t0, ids)

    def f4_model_outage(self, n: int, seconds: float = 3.0, seed0: int = 0) -> Result:
        """The model returns 429 for ``seconds`` (30 s at production time), then, after a gap, times out for as long.
        Tasks go to waiting_retry with backoff and come back; none may fail. The delay is measured two ways: per
        task, from the end of a window to its next saved step; and as the mean task latency against the fault-free
        run."""
        self.b.setup()
        ids = self.b.create_tasks(n, "rental", seed0)
        t0 = time.time()
        ws, sender = self._start()
        windows = [("rate_limit", 3.0), ("timeout", 3.0 + seconds + 4.0)]
        ends: list[tuple[float, list[str]]] = []
        state: dict[str, float] = {"k": 0, "end": -1.0}

        def during(elapsed: float) -> None:
            k = int(state["k"])
            if state["end"] > 0 and elapsed >= state["end"]:
                waiting = [t for t, st in self.b.states().items() if st == "waiting_retry"]
                ends.append((time.time(), waiting))
                state["end"] = -1.0
            if k < len(windows) and state["end"] < 0 and elapsed >= windows[k][1]:
                self.svc.control(windows[k][0], seconds)
                state["k"], state["end"] = k + 1, elapsed + seconds

        self._wait(n, during=during, poll=0.1)
        res = self._finish(Result("F4 model 429, then timeouts", "v2", n), ws, sender, t0, ids)
        s = self.svc.stats()
        res.injections = int(s.get("rate_limited", 0)) + int(s.get("timed_out", 0))
        saves = sorted(ts for (_, _, _, ts) in self.b.step_saves())
        recovery = [round(min((ts for ts in saves if ts > at), default=at) - at, 2) for at, _ in ends]
        parked = max((len(w) for _, w in ends), default=0)
        res.detail.update({"model calls refused": {"rate_limited": s.get("rate_limited"),
                                                    "timed_out": s.get("timed_out")},
                           "first saved step after each window s": recovery,
                           "tasks in waiting_retry at a window end, most": parked})
        extra = ""
        if self.fault_free_wall is not None:
            extra = (f"; wall time {res.wall_s:.1f} s against {self.fault_free_wall:.1f} s without the fault "
                     f"(+{res.wall_s - self.fault_free_wall:.1f} s for {2 * seconds:g} s of outage)")
            res.detail["added wall time s"] = round(res.wall_s - self.fault_free_wall, 2)
        res.note = (f"{s.get('rate_limited')} calls got 429 and {s.get('timed_out')} timed out over two {seconds:g} s "
                    f"windows; up to {parked} tasks waited in waiting_retry; first step saved {recovery} s after "
                    f"each window{extra}")
        return res

    def f5_db_drop(self, n: int, drops: int = 4, every_s: float = 5.0, seed0: int = 0) -> Result:
        """Terminate every app connection to the database, ``drops`` times. Workers and the sender reconnect; a task
        whose holder lost its connection mid-step is taken over (or re-claimed) when the lease runs out."""
        self.b.setup()
        ids = self.b.create_tasks(n, "rental", seed0)
        t0 = time.time()
        ws, sender = self._start()
        log: list[tuple[str, float, list[str]]] = []
        state: dict[str, float] = {"k": 0, "next": every_s}

        def during(elapsed: float) -> None:
            if state["k"] < drops and elapsed >= state["next"]:
                held = [t for w in self._workers_names() for t in self.b.held_by(w)]
                self.b.drop_connections()
                log.append(("db", time.time(), held))
                state["k"] += 1
                state["next"] += every_s

        self._wait(n, during=during)
        res = self._finish(Result("F5 database connections dropped", "v2", n, injections=int(state["k"]),
                                  resume_limit_s=2 * self.lease), ws, sender, t0, ids)
        res.resume_s = self._resume_times(log, res)
        alive = sum(1 for p in ws if p.returncode in (0, -15, None))
        res.checks["workers survived the drops"] = alive == len(ws)
        return res

    def f6_approval_wait(self, n: int, idle_s: float = 3.0, seed0: int = 0) -> Result:
        """Approvals arrive late. Nobody approves while work remains; once every unfinished task is parked, the
        suite checks that no worker holds any of them, stands for the hours that pass by stopping every worker and
        starting a new fleet (as a redeploy would), and only then approves. Repeats until all tasks end (a task can
        ask more than once). The clock is simulated: no timer in this backend depends on the wait's length."""
        self.b.setup()
        ids = self.b.create_tasks(n, "rental", seed0)
        t0 = time.time()
        ws, sender = self._start()
        rounds, parked_max, held_while_parked, restarts = 0, 0, 0, 0
        deadline = t0 + self.timeout
        while time.time() < deadline:
            st = self.b.states()
            if sum(1 for t in ids if st.get(t) in TERMINAL) >= n:
                break
            if any(st.get(t) in ("queued", "running", "waiting_retry") for t in ids):
                time.sleep(0.25)
                continue
            parked = [t for t in ids if st.get(t) == "waiting_approval"]
            parked_max = max(parked_max, len(parked))
            held_while_parked += sum(len(self.b.held_by(w)) for w in self._workers_names())
            for p in ws:                     # hours pass: the whole fleet goes away ...
                p.send_signal(signal.SIGKILL)
                p.wait()
            time.sleep(idle_s)
            ws = [self.b.start_worker(w) for w in self._workers_names()]   # ... and a new one comes up
            restarts += 1
            self.b.approve_pending()
            rounds += 1
        res = self._finish(Result("F6 approval arrives late", "v2", n, injections=rounds), ws, sender, t0, ids)
        res.checks["tasks parked"] = parked_max > 0
        res.checks["every worker free while tasks waited"] = held_while_parked == 0
        res.checks["parked tasks finished on a new fleet"] = res.done == n
        res.detail.update({"approval rounds": rounds, "most tasks parked at once": parked_max,
                           "fleet restarts while parked": restarts})
        res.note = (f"{rounds} approval rounds, up to {parked_max} tasks parked at once with no worker held; "
                    f"the fleet was killed and replaced {restarts} times while they waited")
        return res

    def f7_rls(self) -> Result:
        """A query that forgets its tenant filter (backend A only: B has no business tables of its own)."""
        check = getattr(self.b, "rls_check", None)
        if not callable(check):
            return Result("F7 query without a tenant filter", "v2", 0, note="not applicable to this backend")
        self.b.setup()
        out: dict[str, Any] = check()
        res = Result("F7 query without a tenant filter", "v2", 0)
        res.checks = out["checks"]
        res.detail = out.get("detail", {})
        res.note = out.get("note", "")
        return res

    def r1_reactor_deadline(self, n: int = 30, seconds: float = 4.0, seed0: int = 0) -> Result:
        """Reactor tasks (offload variant: the plant's own PI loop keeps running) with a per-step model deadline.
        The model times out for ``seconds`` (40 s at production time). A late model must not stall the plant: the
        step takes the code default action at the deadline and is marked degraded; no task waits or fails. The same
        tasks run once without the fault to compare the plant checks (backend A only)."""
        report = getattr(self.b, "reactor_report", None)
        if not callable(report):
            return Result("R1 reactor: model late, deadline", "v3", 0, note="not applicable to this backend")

        def one(fault: bool) -> tuple[Result, dict[str, Any]]:
            self.b.setup()
            ids = self.b.create_tasks(n, "reactor", seed0)
            t0 = time.time()
            ws, sender = self._start()
            state = {"on": False}

            def during(elapsed: float) -> None:
                if fault and not state["on"] and elapsed >= 2.0:
                    self.svc.control("timeout", seconds)
                    state["on"] = True

            self._wait(n, during=during, poll=0.1)
            res = Result("R1 reactor: model late, deadline", "v3", n, control=True)  # effects differ by design
            res = self._finish(res, ws, sender, t0, ids)
            res.control = False
            return res, report()

        _, clean = one(False)
        res, late = one(True)
        res.injections = int(self.svc.stats().get("timed_out", 0))
        res.checks["steps degraded, not stalled"] = late["degraded_steps"] > 0
        res.checks["no task waited for the model"] = late["retries"] == 0
        res.checks["every step within the deadline (+0.5 s)"] = late["max_step_gap_s"] <= late["deadline_s"] + 0.5
        for k in ("no_trip", "time_in_band"):
            res.checks[f"plant check {k} as without the fault"] = late["checks"].get(k, 0) >= clean["checks"].get(k, 0)
        res.detail = {"fault-free": clean, "model late": late}
        acked = (clean["checks"].get("alarms_acked_in_time"), late["checks"].get("alarms_acked_in_time"))
        res.note = (f"{late['degraded_steps']} of {late['steps']} steps degraded; checks that need the model fail in "
                    f"the window as expected (alarms acknowledged in time: {acked[0]} -> {acked[1]} of {n} tasks)")
        return res


def loc(paths: list[Path]) -> int:
    return sum(sum(1 for line in p.read_text().splitlines() if line.strip() and not line.strip().startswith("#"))
               for p in paths)


def env_with(extra: dict[str, str] | None) -> dict[str, str]:
    env = dict(os.environ)
    env.update(extra or {})
    return env
