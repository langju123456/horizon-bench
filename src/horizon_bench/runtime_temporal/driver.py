"""Run one T14 fault scenario on Temporal end to end and write its measurements (reports/t14-runtime/PLAN.md).

    python -m horizon_bench.runtime_temporal.driver --scenario F1 --tasks 150 --out reports/t14-runtime/temporal

It starts a fresh Temporal dev server (on-disk, so a server restart keeps state), the sink and the workers as
processes, starts one workflow per ticket at a steady arrival rate, answers approvals, injects the scenario's fault,
waits for every ticket, then measures from the sink and the workflow results:

* tasks lost: tickets not finished by the deadline, or failed;
* duplicate side effects: keys the sink received more than once (it applies each key once, so "applied twice" is
  zero by construction; the deliveries are what a receiver without idempotency keys would have applied twice);
* missing or unexpected effects against a fault-free run of the same tickets;
* resume time: from the fault until each interrupted step finishes on a live worker (p50, p95);
* throughput and per-ticket latency, to compare with the fault-free scenario F0.
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import json
import math
import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import httpx
from temporalio.client import Client
from temporalio.service import RPCError

from horizon_bench.runtime_temporal import workload
from horizon_bench.runtime_temporal.worker import TASK_QUEUE

SCENARIOS = {
    "F0": "no fault (baseline)",
    "F1": "kill -9 a worker mid-run, three times, each replaced 1 s later",
    "F2": "pause a worker (SIGSTOP) past its activity timeouts, then resume it; three times",
    "F3": "crash a worker right after a side effect is sent, before Temporal records the completion",
    "F3n": "F3 with the side effect sent blindly on retry (no check with the receiver first): Temporal alone",
    "F4": "model returns 429 for 30 s",
    "F5": "kill -9 the Temporal server, restart it 5 s later on the same database",
    "F6": "approvals arrive 20 s later; every worker is replaced while the tickets wait",
}
FAULT_AT_S = (5.0, 10.0, 15.0)  # F1, F2: three hits; the others use the first


class Cluster:
    """The processes of one run: Temporal dev server, sink, workers."""

    def __init__(self, workdir: Path, workers: int, slots: int, port: int, sink_port: int) -> None:
        self.dir, self.n, self.slots, self.port, self.sink_port = workdir, workers, slots, port, sink_port
        self.server: subprocess.Popen[bytes] | None = None
        self.sink: subprocess.Popen[bytes] | None = None
        self.workers: dict[str, subprocess.Popen[bytes]] = {}
        self.next_id = 1

    @property
    def address(self) -> str:
        return f"127.0.0.1:{self.port}"

    @property
    def sink_url(self) -> str:
        return f"http://127.0.0.1:{self.sink_port}"

    def _log(self, name: str) -> Any:
        return open(self.dir / f"{name}.log", "ab")

    def start_server(self) -> None:
        self.server = subprocess.Popen(
            ["temporal", "server", "start-dev", "--headless", "--port", str(self.port), "--db-filename",
             str(self.dir / "temporal.db"), "--log-level", "error"], stdout=self._log("server"),
            stderr=subprocess.STDOUT)

    def start_sink(self) -> None:
        self.sink = subprocess.Popen([sys.executable, "-m", "horizon_bench.runtime_temporal.sink", "--port",
                                      str(self.sink_port), "--db", str(self.dir / "sink.sqlite")],
                                     stdout=self._log("sink"), stderr=subprocess.STDOUT)

    def start_worker(self) -> str:
        wid = f"w{self.next_id}"
        self.next_id += 1
        self.workers[wid] = subprocess.Popen(
            [sys.executable, "-m", "horizon_bench.runtime_temporal.worker", "--id", wid, "--address", self.address,
             "--sink", self.sink_url, "--slots", str(self.slots)], stdout=self._log(wid), stderr=subprocess.STDOUT)
        return wid

    def live_workers(self) -> list[str]:
        return [w for w, p in self.workers.items() if p.poll() is None]

    def stop(self) -> None:
        procs = [*self.workers.values(), self.sink, self.server]
        for p in procs:
            if p is not None and p.poll() is None:
                p.send_signal(signal.SIGCONT)
                p.kill()
        for p in procs:
            if p is not None:
                p.wait()


async def connect(address: str, deadline_s: float = 60.0) -> Client:
    end = time.time() + deadline_s
    while True:
        try:
            return await Client.connect(address)
        except Exception:
            if time.time() > end:
                raise
            await asyncio.sleep(0.5)


async def wait_http(url: str, deadline_s: float = 30.0) -> None:
    end = time.time() + deadline_s
    async with httpx.AsyncClient() as http:
        while True:
            try:
                (await http.get(url)).raise_for_status()
                return
            except Exception:
                if time.time() > end:
                    raise
                await asyncio.sleep(0.2)


async def run(scenario: str, n_tasks: int, workers: int, slots: int, deadline_s: float,
              rate: float) -> dict[str, Any]:
    workdir = Path(tempfile.mkdtemp(prefix=f"t14-{scenario}-"))
    cluster = Cluster(workdir, workers, slots, port=7233, sink_port=8765)
    cluster.start_server()
    cluster.start_sink()
    await wait_http(cluster.sink_url + "/stats")
    client = await connect(cluster.address)
    for _ in range(workers):
        cluster.start_worker()
    http = httpx.AsyncClient(timeout=5.0)
    tasks = workload.tasks(n_tasks)
    run_id = f"t14-{scenario}-{int(time.time())}"
    started: dict[str, float] = {}
    finished: dict[str, float] = {}
    results: dict[str, Any] = {}
    failed: dict[str, str] = {}
    fault: dict[str, Any] = {"scenario": scenario, "description": SCENARIOS[scenario]}
    approval_delay = 20.0 if scenario == "F6" else 0.3
    t0 = time.time()
    stop = asyncio.Event()
    signalled: dict[str, float] = {}

    async def call(fn: Any, *args: Any) -> Any:  # retry through a server restart
        while True:
            try:
                return await fn(*args)
            except RPCError:
                await asyncio.sleep(0.5)

    async def start_all() -> None:
        for i, task in enumerate(tasks):
            await asyncio.sleep(max(0.0, t0 + i / rate - time.time()))
            wid = f"{run_id}-{task.task_id}"
            started[task.task_id] = time.time()
            await call(lambda w=wid, t=task: client.start_workflow("RentalTicket", t.to_dict(), id=w,
                                                                 task_queue=TASK_QUEUE))

    async def wait_one(task: workload.Task) -> None:
        while task.task_id not in started:
            await asyncio.sleep(0.1)
        handle = client.get_workflow_handle(f"{run_id}-{task.task_id}")
        while True:
            try:
                results[task.task_id] = await handle.result()
                finished[task.task_id] = time.time()
                return
            except RPCError:
                await asyncio.sleep(0.5)
            except Exception as e:  # the workflow failed
                failed[task.task_id] = repr(e)[:200]
                return

    async def approvals() -> None:
        since, due = 0.0, []
        while not stop.is_set():
            events = (await http.get(cluster.sink_url + "/events", params={"since": since})).json()
            for e in events:
                since = max(since, e["ts"] + 1e-6)
                if e["kind"] == "approval_asked":
                    due.append((time.time() + approval_delay, e["task_id"]))
            for when, tid in [d for d in due if d[0] <= time.time()]:
                due.remove((when, tid))
                h = client.get_workflow_handle(f"{run_id}-{tid}")
                await call(h.signal, "approve", "approve")
                signalled[tid] = time.time()
            await asyncio.sleep(0.25)

    async def supervise() -> None:  # a process manager: restart crashed workers (F3), keep the count
        while not stop.is_set():
            if scenario in ("F3", "F3n"):
                for wid in list(cluster.workers):
                    if cluster.workers[wid].poll() is not None:
                        del cluster.workers[wid]
                        fault.setdefault("crashes", []).append({"worker": wid, "seen": time.time()})
                        cluster.start_worker()
            await asyncio.sleep(0.5)

    async def inject() -> None:
        if scenario in ("F0", "F3", "F3n"):
            return
        if scenario in ("F1", "F2"):
            for at in FAULT_AT_S:
                await asyncio.sleep(max(0.0, t0 + at - time.time()))
                busy = busiest(await events_since(http, cluster.sink_url, time.time() - 1.0), cluster.live_workers())
                hit = {"worker": busy, "at": time.time()}
                fault.setdefault("hits", []).append(hit)
                if scenario == "F1":
                    cluster.workers[busy].kill()
                    await asyncio.sleep(1.0)
                    cluster.start_worker()
                else:
                    cluster.workers[busy].send_signal(signal.SIGSTOP)
                    await asyncio.sleep(4.0)  # twice the 2 s activity timeout
                    cluster.workers[busy].send_signal(signal.SIGCONT)
            return
        await asyncio.sleep(FAULT_AT_S[1])
        fault["at"] = time.time()
        if scenario == "F4":
            await http.post(cluster.sink_url + "/fault", json={"storm_until": time.time() + 30.0})
        elif scenario == "F5":
            assert cluster.server is not None
            cluster.server.kill()
            cluster.server.wait()
            await asyncio.sleep(5.0)
            cluster.start_server()
            fault["restarted_at"] = time.time()
        elif scenario == "F6":
            await asyncio.sleep(3.0)  # tickets are now waiting on approvals
            old = cluster.live_workers()
            for wid in old:
                cluster.workers[wid].kill()
            fault["workers_replaced"] = old
            await asyncio.sleep(2.0)
            for _ in range(workers):
                cluster.start_worker()

    if scenario in ("F3", "F3n"):
        await http.post(cluster.sink_url + "/fault", json={"crash_after_send_every": 10,
                                                           "skip_check": scenario == "F3n"})
    side = [asyncio.create_task(c()) for c in (approvals, supervise, inject)]
    with contextlib.suppress(TimeoutError):
        await asyncio.wait_for(asyncio.gather(start_all(), *(wait_one(t) for t in tasks)), timeout=deadline_s)
    stop.set()
    for s in side:
        s.cancel()
    history = await history_size(client, [f"{run_id}-{t}" for t in list(finished)[:30]])
    stats = (await http.get(cluster.sink_url + "/stats")).json()
    events = (await http.get(cluster.sink_url + "/events", params={"since": 0})).json()
    applied = set((await http.get(cluster.sink_url + "/applied")).json())
    await http.aclose()
    cluster.stop()
    out = measure(scenario, tasks, started, finished, results, failed, fault, stats, events, applied, t0, workdir,
                  signalled)
    out["history"] = history
    return out


def measure(scenario: str, tasks: list[workload.Task], started: dict[str, float], finished: dict[str, float],
            results: dict[str, Any], failed: dict[str, str], fault: dict[str, Any], stats: dict[str, Any],
            events: list[dict[str, Any]], applied: set[str], t0: float, workdir: Path,
            signalled: dict[str, float]) -> dict[str, Any]:
    expected = {f"{t.task_id}:{e.split(':')[0]}:0" for t in tasks for e in workload.expected_effects(t.to_dict())}
    lat = [finished[k] - started[k] for k in finished]
    out: dict[str, Any] = {
        "backend": "temporal", "scenario": scenario, "description": SCENARIOS[scenario], "tasks": len(tasks),
        "tasks_completed": len(finished), "tasks_lost": len(tasks) - len(finished), "tasks_failed": len(failed),
        "failures": dict(list(failed.items())[:5]),
        "duplicate_side_effects": stats["keys_delivered_more_than_once"], "extra_deliveries": stats["extra_deliveries"],
        "applied_twice": 0, "delivery_attempts": stats["delivery_attempts"],
        "missing_effects": len(expected - applied), "unexpected_effects": len(applied - expected),
        "expected_effects": len(expected),
        "throughput_tasks_per_s": round(len(finished) / (max(finished.values()) - t0), 3) if finished else 0.0,
        "latency_p50_s": pct(lat, 50, 3), "latency_p95_s": pct(lat, 95, 3),
        "activity_retries": len({(e["task_id"], e["step"], e["kind"]) for e in events if (e["attempt"] or 1) > 1}),
        "duration_s": round(max(finished.values()) - t0, 1) if finished else None,
        "fault": {k: (round(v - t0, 2) if k.endswith("at") and isinstance(v, float) else v) for k, v in fault.items()
                  if k not in ("crashes", "hits")},
        "workdir": str(workdir),
    }
    times: list[float] = []
    if scenario in ("F1", "F2"):
        interrupted = late = 0
        for hit in fault.get("hits", []):
            r = resume_times(events, float(hit["at"]), str(hit["worker"]))
            times += r["_times"]
            interrupted += r["steps_interrupted"]
            late += r["late_completions_from_faulted_worker"]
        out.update({"hits": len(fault.get("hits", [])), "steps_interrupted": interrupted, "steps_resumed": len(times),
                    "resume_p50_s": pct(times, 50, 2), "resume_p95_s": pct(times, 95, 2),
                    "late_completions_from_faulted_worker": late})
    elif scenario == "F5":
        out.update({k: v for k, v in resume_times(events, float(fault["at"]), None).items() if k != "_times"})
    elif scenario in ("F3", "F3n"):
        crashes = fault.get("crashes", [])
        for c in crashes:  # the crash happened at most 0.5 s before the supervisor saw it
            r = resume_times(events, float(c["seen"]) - 0.5, str(c["worker"]))
            times += r.pop("_times")
        out.update({"worker_crashes": len(crashes), "steps_resumed": len(times), "resume_p50_s": pct(times, 50, 2),
                    "resume_p95_s": pct(times, 95, 2)})
    elif scenario == "F6":
        waits = [finished[t] - signalled[t] for t in signalled if t in finished]
        out.update({"tickets_waiting_on_approval": len(signalled), "approval_to_finish_p50_s": pct(waits, 50, 2),
                    "approval_to_finish_p95_s": pct(waits, 95, 2)})
    return out


async def history_size(client: Client, workflow_ids: list[str]) -> dict[str, Any]:
    """Events and bytes of finished tickets' histories: what Temporal stores per ticket (limits: 51,200 events and
    50 MB per history, 2 MB per payload)."""
    events, sizes = [], []
    for wid in workflow_ids:
        try:
            h = await client.get_workflow_handle(wid).fetch_history()
        except Exception:
            continue
        events.append(len(h.events))
        sizes.append(len(h.to_json()))
    return {"sampled": len(events), "events_p50": pct([float(e) for e in events], 50, 0),
            "events_max": max(events) if events else None, "json_bytes_p50": pct([float(x) for x in sizes], 50, 0),
            "json_bytes_max": max(sizes) if sizes else None}


async def events_since(http: httpx.AsyncClient, sink: str, since: float) -> list[dict[str, Any]]:
    return list((await http.get(sink + "/events", params={"since": since})).json())


def busiest(events: list[dict[str, Any]], live: list[str]) -> str:
    """The live worker with the most activity in the last second, so a hit lands on work in flight."""
    counts = {w: 0 for w in live}
    for e in events:
        if e["worker"] in counts:
            counts[e["worker"]] += 1
    return max(live, key=lambda w: counts[w])


def pct(xs: list[float], q: float, nd: int) -> float | None:
    """Nearest-rank percentile."""
    if not xs:
        return None
    ys = sorted(xs)
    return round(ys[max(0, math.ceil(q / 100 * len(ys)) - 1)], nd)


def resume_times(events: list[dict[str, Any]], at: float, victim: str | None) -> dict[str, Any]:
    """For each step in flight at the fault, seconds until it finished; a step on the faulted worker must finish
    on another worker (F1, F2, F3), any step counts for a server outage (F5)."""
    open_steps: dict[tuple[str, int, str], str] = {}
    events = [e for e in events if e.get("step") is not None and e.get("task_id") is not None]
    for e in events:
        if e["ts"] >= at:
            break
        kind = str(e["kind"])
        base = kind.rsplit("_", 1)[0]
        key = (str(e["task_id"]), int(e["step"]), base)
        if kind.endswith("_start"):
            open_steps[key] = str(e["worker"])
        elif kind.endswith("_end"):
            open_steps.pop(key, None)
    interrupted = [k for k, w in open_steps.items() if victim is None or w == victim]
    times: list[float] = []
    late_from_victim = 0
    for key in interrupted:
        ends = [e for e in events if e["ts"] >= at and (str(e["task_id"]), int(e["step"]), str(e["kind"])[:-4])
                == key and str(e["kind"]).endswith("_end")]
        others = [e for e in ends if e["worker"] != victim]
        late_from_victim += sum(1 for e in ends if e["worker"] == victim)
        pick = others or ends
        if pick:
            times.append(pick[0]["ts"] - at)
    return {"steps_interrupted": len(interrupted), "steps_resumed": len(times), "resume_p50_s": pct(times, 50, 2),
            "resume_p95_s": pct(times, 95, 2), "late_completions_from_faulted_worker": late_from_victim,
            "_times": times}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenario", choices=sorted(SCENARIOS), required=True)
    ap.add_argument("--tasks", type=int, default=300)
    ap.add_argument("--rate", type=float, default=15.0, help="tickets started per second")
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--slots", type=int, default=8)
    ap.add_argument("--deadline", type=float, default=600.0)
    ap.add_argument("--out", default="reports/t14-runtime/temporal")
    args = ap.parse_args()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    res = asyncio.run(run(args.scenario, args.tasks, args.workers, args.slots, args.deadline, args.rate))
    (out_dir / f"{args.scenario}.json").write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print(json.dumps({k: v for k, v in res.items() if k not in ("failures",)}, ensure_ascii=False), flush=True)
    os._exit(0)


if __name__ == "__main__":
    main()
