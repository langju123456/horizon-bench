"""T14 backend C fault runs: N rental shifts on W LangGraph workers, with one fault per scenario.

    HB_PG_DSN=postgresql://user@host:port/db python scripts/t14_langgraph_faults.py all --tasks 100 --workers 8

Scenarios: baseline (no fault), f1 (kill -9 a busy worker every 1-3 s), f3 (crash after a side effect is sent,
before the checkpoint), f4 (the model answers 429 or times out for 3 s, three storms), f6 (approval arrives
after a long wait, with every worker killed and replaced while the tasks wait), f1-exit (f1 with
durability="exit", for contrast), baseline-async and baseline-exit (no fault, lighter durability).
Times are scaled 10x down: lease 3 s, heartbeat 1 s, storm 3 s.

Each scenario writes reports/t14-runtime/langgraph-runs/<name>.json; ``summary`` prints the table.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import signal
import statistics
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from horizon_bench.runtime_langgraph import queue, worker

OUT = Path("reports/t14-runtime/langgraph-runs")
LEASE_S, HEARTBEAT_S = 3.0, 1.0


@dataclass
class Scenario:
    name: str
    approval_wait_s: float = 0.2
    crash_prob: float = 0.0
    durability: str = "sync"
    kill_every: tuple[float, float] | None = None  # F1: kill -9 a busy worker every U(a, b) s
    storms: int = 0  # F4: storms of STORM_S, one every STORM_GAP_S
    restart_all_at: float | None = None  # F6: kill -9 every worker once, this many seconds in
    notes: list[str] = field(default_factory=list)


STORM_S, STORM_GAP_S = 3.0, 6.0
SCENARIOS = {
    "baseline": Scenario("baseline"),
    "f1": Scenario("f1", kill_every=(1.0, 3.0)),
    "f3": Scenario("f3", crash_prob=0.08),
    "f4": Scenario("f4", storms=3),
    "f6": Scenario("f6", approval_wait_s=8.0, restart_all_at=6.0),
    "f1-exit": Scenario("f1-exit", kill_every=(1.0, 3.0), durability="exit"),
    # fault-free with lighter durability: the difference to baseline is what the per-step checkpoint costs
    "baseline-async": Scenario("baseline-async", durability="async"),
    "baseline-exit": Scenario("baseline-exit", durability="exit"),
}


class Pool:
    def __init__(self, dsn: str, sc: Scenario, n: int) -> None:
        self.dsn, self.sc, self.seq = dsn, sc, 0
        self.procs: dict[str, subprocess.Popen[bytes]] = {}
        for _ in range(n):
            self.spawn()

    def spawn(self) -> None:
        name = f"w{self.seq:03d}"
        self.seq += 1
        cmd = [sys.executable, "-m", "horizon_bench.runtime_langgraph.worker", "--name", name,
               "--lease", str(LEASE_S), "--heartbeat", str(HEARTBEAT_S),
               "--approval-wait", str(self.sc.approval_wait_s), "--crash-prob", str(self.sc.crash_prob),
               "--durability", self.sc.durability]
        env = {**os.environ, "HB_PG_DSN": self.dsn, "PYTHONWARNINGS": "ignore"}
        self.procs[name] = subprocess.Popen(cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

    def reap(self) -> int:
        """Replace workers that died (F3 crashes); returns how many."""
        dead = [n for n, p in self.procs.items() if p.poll() is not None]
        for n in dead:
            del self.procs[n]
            self.spawn()
        return len(dead)

    def kill(self, name: str) -> None:
        p = self.procs.pop(name)
        p.send_signal(signal.SIGKILL)
        p.wait()
        self.spawn()

    def stop(self) -> None:
        for p in self.procs.values():
            p.send_signal(signal.SIGTERM)
        for p in self.procs.values():
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                p.kill()


def run(dsn: str, sc: Scenario, n_tasks: int, n_workers: int, timeout_s: float) -> dict[str, Any]:
    worker.setup(dsn, reset=True)
    conn = queue.connect(dsn)
    queue.enqueue(conn, [(f"t{i:04d}", f"tenant{i % 3}", i) for i in range(n_tasks)])
    rng = random.Random(f"t14-lg:{sc.name}")
    t0 = time.monotonic()
    pool = Pool(dsn, sc, n_workers)
    next_kill = t0 + rng.uniform(*sc.kill_every) if sc.kill_every else None
    storm_at = [t0 + 2.0 + i * STORM_GAP_S for i in range(sc.storms)]
    restarted, crashes, kills = False, 0, 0
    waiting_peak, leased_while_waiting = 0, 0
    try:
        while queue.open_count(conn) and time.monotonic() - t0 < timeout_s:
            now = time.monotonic()
            crashes += pool.reap()
            if next_kill and now >= next_kill:
                row = conn.execute("""select lease_owner, task_id from lg_tasks where status = 'running'
                                      and lease_expires_at > now() order by random() limit 1""").fetchone()
                if row and row[0] in pool.procs:
                    queue.event(conn, "kill", row[1], row[0])
                    pool.kill(row[0])
                    kills += 1
                next_kill = now + rng.uniform(*sc.kill_every)  # type: ignore[misc]
            if storm_at and now >= storm_at[0]:
                storm_at.pop(0)
                conn.execute("""insert into lg_faults (name, until) values ('storm', clock_timestamp()
                                + make_interval(secs => %s)) on conflict (name) do update set until = excluded.until""",
                             (STORM_S,))
                queue.event(conn, "storm", "", "")
            if sc.restart_all_at is not None and not restarted and now - t0 >= sc.restart_all_at:
                held = conn.execute("""select lease_owner, task_id from lg_tasks where status = 'running'
                                       and lease_expires_at > now()""").fetchall()
                for owner, task in held:
                    queue.event(conn, "kill", task, owner)
                for name in list(pool.procs):
                    pool.kill(name)
                kills += len(held)
                restarted = True
            w, held_w = conn.execute("""select count(*) filter (where status = 'waiting_approval'),
                                         count(*) filter (where status = 'waiting_approval' and lease_owner is not null)
                                         from lg_tasks""").fetchone()  # type: ignore[misc]
            waiting_peak, leased_while_waiting = max(waiting_peak, w), max(leased_while_waiting, held_w)
            time.sleep(0.05)
    finally:
        pool.stop()
    wall = time.monotonic() - t0
    res = measure(conn, sc, n_tasks, n_workers, wall)
    res.update(kills=kills, crashes_restarted=crashes, waiting_peak=waiting_peak,
               leased_while_waiting=leased_while_waiting)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{sc.name}.json").write_text(json.dumps(res, indent=2) + "\n")
    return res


def pct(xs: list[float], q: float) -> float | None:
    if not xs:
        return None
    xs = sorted(xs)
    return round(xs[min(len(xs) - 1, round(q * (len(xs) - 1)))], 3)


def measure(conn: Any, sc: Scenario, n_tasks: int, n_workers: int, wall: float) -> dict[str, Any]:
    q = conn.execute
    done, ok = q("select count(*), count(*) filter (where report_ok) from lg_tasks where status = 'done'").fetchone()
    deliveries, keys = q("select count(*), count(distinct key) from lg_sink").fetchone()
    effects = q("select count(*) from lg_effects").fetchone()[0]
    dup_keys = q("select count(*) from (select key from lg_sink group by key having count(*) > 1) d").fetchone()[0]
    # resume: from a kill (F1, F6) or a crash (F3) to the next claim of that task by any worker
    resume = [r[0] for r in q("""
        with f as (select task_id, at from lg_events where kind = 'kill'
                   union all select split_part(key, ':', 1), at from lg_crashed)
        select extract(epoch from (select min(c.claimed_at) from lg_claims c
                                   where c.task_id = f.task_id and c.claimed_at > f.at) - f.at)
        from f""").fetchall() if r[0] is not None]
    service = [float(r[0]) for r in q("""select extract(epoch from t.finished_at - c.first) from lg_tasks t
        join (select task_id, min(claimed_at) first from lg_claims group by 1) c using (task_id)
        where t.status = 'done'""").fetchall()]
    waits = [float(r[0]) for r in q("""select extract(epoch from approval_ready_at - approval_requested_at)
        from lg_tasks where approval_requested_at is not null""").fetchall()]
    ev = dict(q("select kind, count(*) from lg_events group by 1").fetchall())
    ckpt = q("select count(*), count(distinct thread_id) from checkpoints").fetchone()
    size = q("""select pg_total_relation_size('checkpoints') + pg_total_relation_size('checkpoint_blobs')
                + pg_total_relation_size('checkpoint_writes')""").fetchone()[0]
    # a delivery made while a later claim of the task (another worker, higher token) already existed
    zombie = q("""select count(*) from lg_sink s where exists (
        select 1 from lg_claims c2 where c2.task_id = s.task_id and c2.claimed_at < s.at and c2.worker <> s.worker
          and c2.fencing_token > (select max(c.fencing_token) from lg_claims c where c.task_id = s.task_id
                                  and c.worker = s.worker and c.claimed_at < s.at))""").fetchone()[0]
    return {
        "scenario": sc.name, "durability": sc.durability, "tasks": n_tasks, "workers": n_workers,
        "lease_s": LEASE_S, "heartbeat_s": HEARTBEAT_S, "approval_wait_s": sc.approval_wait_s,
        "done": done, "lost": n_tasks - done, "report_ok": ok,
        "deliveries": deliveries, "distinct_keys": keys, "duplicate_deliveries": deliveries - keys,
        "keys_delivered_twice_or_more": dup_keys, "effects_applied": effects, "duplicate_effects": effects - keys,
        "deliveries_after_lease_lost": zombie,
        "resume_n": len(resume), "resume_p50_s": pct(resume, 0.5), "resume_p95_s": pct(resume, 0.95),
        "resume_max_s": pct(resume, 1.0),
        "wall_s": round(wall, 2), "throughput_tasks_per_s": round(done / wall, 3),
        "service_p50_s": pct(service, 0.5), "service_p95_s": pct(service, 0.95),
        "service_mean_s": round(statistics.fmean(service), 3) if service else None,
        "approvals": len(waits), "approval_wait_p50_s": pct(waits, 0.5),
        "events": ev, "checkpoints": ckpt[0], "checkpoints_per_task": round(ckpt[0] / max(1, ckpt[1]), 1),
        "checkpoint_bytes_per_task": int(size / max(1, ckpt[1])),
        "claims": q("select count(*) from lg_claims").fetchone()[0],
    }


def summary() -> None:
    rows = [json.loads(p.read_text()) for p in sorted(OUT.glob("*.json"))]
    base = next((r for r in rows if r["scenario"] == "baseline"), None)
    cols = ["scenario", "durability", "tasks", "lost", "duplicate_deliveries", "duplicate_effects", "kills",
            "crashes_restarted", "resume_p50_s", "resume_p95_s", "wall_s", "throughput_tasks_per_s", "service_p50_s"]
    print("| " + " | ".join([*cols, "overhead_vs_baseline"]) + " |")
    print("|" + "---|" * (len(cols) + 1))
    for r in rows:
        over = (f"{r['wall_s'] / base['wall_s'] - 1:+.0%}" if base and r is not base else "")
        print("| " + " | ".join(str(r.get(c)) for c in cols) + f" | {over} |")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("scenario", choices=[*SCENARIOS, "all", "summary"])
    ap.add_argument("--tasks", type=int, default=100)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--timeout", type=float, default=600.0)
    a = ap.parse_args()
    if a.scenario == "summary":
        summary()
        return 0
    dsn = os.environ["HB_PG_DSN"]
    names = list(SCENARIOS) if a.scenario == "all" else [a.scenario]
    for n in names:
        r = run(dsn, SCENARIOS[n], a.tasks, a.workers, a.timeout)
        print(json.dumps({k: r[k] for k in ("scenario", "done", "lost", "duplicate_deliveries",
                                            "duplicate_effects", "resume_p50_s", "resume_p95_s", "wall_s")}),
              flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
