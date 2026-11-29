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
    pause_every: tuple[float, float] | None = None  # F2: SIGSTOP a busy worker for PAUSE_S, then SIGCONT
    fence_check: bool = True  # our guard before each side effect (off: only the status writes are fenced)
    idem_key: bool = True  # F3 control off: every delivery carries a fresh key, so resends become new effects
    pg_restart_at: float | None = None  # F5: stop Postgres (immediate, like a crash) this many seconds in
    pg_down_s: float = 5.0  # ... and start it again this much later
    notes: list[str] = field(default_factory=list)


STORM_S, STORM_GAP_S = 3.0, 6.0
PAUSE_S = 5.0  # longer than the 3 s lease: another worker takes the task while this one sleeps
SCENARIOS = {
    "baseline": Scenario("baseline"),
    "f1": Scenario("f1", kill_every=(1.0, 3.0)),
    "f3": Scenario("f3", crash_prob=0.08),
    "f4": Scenario("f4", storms=3),
    "f6": Scenario("f6", approval_wait_s=8.0, restart_all_at=6.0),
    "f1-exit": Scenario("f1-exit", kill_every=(1.0, 3.0), durability="exit"),
    # fault-free with lighter durability: the difference to baseline is what the per-step checkpoint costs
    # F2 is not in C's list in the plan; run because it shows what the checkpointer does not fence
    "f2": Scenario("f2", pause_every=(1.0, 3.0)),
    "f3-nokey": Scenario("f3-nokey", crash_prob=0.08, idem_key=False),
    # F5 needs HB_PG_STOP_CMD and HB_PG_START_CMD (how this host stops and starts the server)
    "f5": Scenario("f5", pg_restart_at=8.0),
    "f2-nofence": Scenario("f2-nofence", pause_every=(1.0, 3.0), fence_check=False),
    "baseline-async": Scenario("baseline-async", durability="async"),
    "baseline-exit": Scenario("baseline-exit", durability="exit"),
}


class Pool:
    def __init__(self, dsn: str, sc: Scenario, n: int) -> None:
        self.dsn, self.sc, self.seq = dsn, sc, 0
        self.procs: dict[str, subprocess.Popen[bytes]] = {}
        self.paused: dict[str, float] = {}
        self.started: dict[str, float] = {}
        self.owed: list[float] = []  # respawns held back: a worker that dies at once (no database) waits 1 s
        for _ in range(n):
            self.spawn()

    def spawn(self) -> None:
        name = f"w{self.seq:03d}"
        self.seq += 1
        cmd = [sys.executable, "-m", "horizon_bench.runtime_langgraph.worker", "--name", name,
               "--lease", str(LEASE_S), "--heartbeat", str(HEARTBEAT_S),
               "--approval-wait", str(self.sc.approval_wait_s), "--crash-prob", str(self.sc.crash_prob),
               "--durability", self.sc.durability, *([] if self.sc.fence_check else ["--no-fence-check"]),
               *([] if self.sc.idem_key else ["--no-idem-key"])]
        env = {**os.environ, "HB_PG_DSN": self.dsn, "PYTHONWARNINGS": "ignore"}
        self.procs[name] = subprocess.Popen(cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.started[name] = time.monotonic()

    def reap(self) -> int:
        """Replace workers that died (F3 crashes, F5 lost connections); returns how many."""
        now = time.monotonic()
        dead = [n for n, p in self.procs.items() if p.poll() is not None]
        for n in dead:
            del self.procs[n]
            self.owed.append(now + (1.0 if now - self.started.pop(n, now) < 2.0 else 0.0))
        for at in [a for a in self.owed if a <= now]:
            self.owed.remove(at)
            self.spawn()
        return len(dead)

    def kill(self, name: str) -> None:
        p = self.procs.pop(name)
        p.send_signal(signal.SIGKILL)
        p.wait()
        self.spawn()

    def pause(self, name: str) -> None:
        self.procs[name].send_signal(signal.SIGSTOP)
        self.paused[name] = time.monotonic() + PAUSE_S

    def wake(self) -> None:
        for name, at in list(self.paused.items()):
            if time.monotonic() >= at:
                self.procs[name].send_signal(signal.SIGCONT)
                del self.paused[name]

    def stop(self) -> None:
        for name in self.paused:
            self.procs[name].send_signal(signal.SIGCONT)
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
    next_pause = t0 + rng.uniform(*sc.pause_every) if sc.pause_every else None
    pauses = 0
    storm_at = [t0 + 2.0 + i * STORM_GAP_S for i in range(sc.storms)]
    restarted, crashes, kills = False, 0, 0
    pg_stop_at = t0 + sc.pg_restart_at if sc.pg_restart_at is not None else None
    pg_down: tuple[float, float] | None = None
    waiting_peak, leased_while_waiting = 0, 0
    try:
        while time.monotonic() - t0 < timeout_s:
            now = time.monotonic()
            crashes += pool.reap()
            if pg_stop_at is not None and now >= pg_stop_at:
                pg_stop_at = None
                conn.close()
                subprocess.run(os.environ["HB_PG_STOP_CMD"], shell=True, check=True, capture_output=True)
                down = time.monotonic()
                time.sleep(sc.pg_down_s)
                subprocess.run(os.environ["HB_PG_START_CMD"], shell=True, check=True, capture_output=True)
                conn = _reconnect(dsn)
                pg_down = (down - t0, time.monotonic() - t0)
                queue.event(conn, "pg_up", "", "")
                continue
            if not (queue.open_count(conn) or pool.paused):
                break
            if next_kill and now >= next_kill:
                row = conn.execute("""select lease_owner, task_id from lg_tasks where status = 'running'
                                      and lease_expires_at > now() order by random() limit 1""").fetchone()
                if row and row[0] in pool.procs:
                    queue.event(conn, "kill", row[1], row[0])
                    pool.kill(row[0])
                    kills += 1
                next_kill = now + rng.uniform(*sc.kill_every)  # type: ignore[misc]
            pool.wake()
            if next_pause and now >= next_pause:
                row = conn.execute("""select lease_owner, task_id from lg_tasks where status = 'running'
                                      and lease_expires_at > now() order by random() limit 1""").fetchone()
                if row and row[0] in pool.procs and row[0] not in pool.paused:
                    queue.event(conn, "pause", row[1], row[0])
                    pool.pause(row[0])
                    pauses += 1
                next_pause = now + rng.uniform(*sc.pause_every)  # type: ignore[misc]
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
        wall = time.monotonic() - t0
        if sc.pause_every:
            time.sleep(1.5)  # let the last woken zombie write what it will before the workers stop
        pool.stop()
    res = measure(conn, sc, n_tasks, n_workers, wall)
    res.update(kills=kills, pauses=pauses, crashes_restarted=crashes, waiting_peak=waiting_peak,
               leased_while_waiting=leased_while_waiting, idem_key=sc.idem_key)
    if pg_down is not None:
        # from the server coming back to the first shift finished afterwards: how long the stall outlasts the outage
        first = conn.execute("""select extract(epoch from min(finished_at) - (select max(at) from lg_events
                                where kind = 'pg_up')) from lg_tasks where finished_at > (select max(at)
                                from lg_events where kind = 'pg_up')""").fetchone()[0]
        res.update(pg_down_from_s=round(pg_down[0], 2), pg_down_s=round(pg_down[1] - pg_down[0], 2),
                   first_finish_after_up_s=round(float(first), 2) if first is not None else None)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{sc.name}.json").write_text(json.dumps(res, indent=2) + "\n")
    return res


def _reconnect(dsn: str, tries: int = 100) -> Any:
    for _ in range(tries):
        try:
            return queue.connect(dsn)
        except Exception:  # the server is still starting
            time.sleep(0.2)
    raise RuntimeError("Postgres did not come back")


def pct(xs: list[float], q: float) -> float | None:
    if not xs:
        return None
    xs = sorted(xs)
    return round(xs[min(len(xs) - 1, round(q * (len(xs) - 1)))], 3)


def measure(conn: Any, sc: Scenario, n_tasks: int, n_workers: int, wall: float) -> dict[str, Any]:
    q = conn.execute
    done, ok = q("select count(*), count(*) filter (where report_ok) from lg_tasks where status = 'done'").fetchone()
    # ``logical`` is the effect the sender meant; it equals ``key`` except in the no-key control (f3-nokey)
    deliveries, keys = q("select count(*), count(distinct coalesce(logical, key)) from lg_sink").fetchone()
    effects = q("select count(*) from lg_effects").fetchone()[0]
    dup_keys = q("""select count(*) from (select coalesce(logical, key) from lg_sink group by 1
                    having count(*) > 1) d""").fetchone()[0]
    # resume: from a kill (F1, F6) or a crash (F3) to the next claim of that task by any worker
    resume = [float(r[0]) for r in q("""
        with f as (select task_id, at from lg_events where kind in ('kill', 'pause')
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
    # two checkpoints with the same parent: two workers advanced the same thread (the checkpointer is not fenced)
    forks = q("""select count(*) from (select thread_id, parent_checkpoint_id from checkpoints
                 where parent_checkpoint_id is not null group by 1, 2 having count(*) > 1) d""").fetchone()[0]
    return {
        "scenario": sc.name, "fence_check": sc.fence_check, "thread_forks": forks, "durability": sc.durability,
        "tasks": n_tasks, "workers": n_workers,
        "lease_s": LEASE_S, "heartbeat_s": HEARTBEAT_S, "approval_wait_s": sc.approval_wait_s,
        "done": done, "lost": n_tasks - done, "report_ok": ok, "done_without_report": done - ok,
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


def timetravel(dsn: str) -> dict[str, Any]:
    """Time travel on one finished thread: its history, a replay from a mid checkpoint, and a fork that answers
    the approval with "reject" instead of "approve". Shows what replays re-execute (and so re-send)."""
    from langgraph.checkpoint.postgres import PostgresSaver
    from langgraph.types import Command

    from horizon_bench.runtime_langgraph.graph import Runtime, build

    worker.setup(dsn, reset=True)
    conn = queue.connect(dsn)
    app = build().compile(checkpointer=PostgresSaver(worker.saver_conn(dsn)))
    rt = Runtime(dsn, "tt")
    for seed in range(50):  # the first shift that asks for an approval
        tid = f"tt{seed:03d}"
        queue.enqueue(conn, [(tid, "tenant0", seed)])
        parked = False
        while (c := queue.claim(conn, "tt", LEASE_S)) is not None:
            parked |= worker.run_one(app, rt, c, approval_wait_s=0.0, durability="sync") == "parked"
            time.sleep(0.01)
        if parked:
            break
    cfg: dict[str, Any] = {"configurable": {"thread_id": tid, "rt": rt}, "recursion_limit": worker.RECURSION_LIMIT}
    history = list(app.get_state_history(cfg))  # newest first
    final = history[0].values
    sent = lambda: conn.execute("select count(*) from lg_sink where task_id = %s", (tid,)).fetchone()[0]  # noqa: E731
    sent0 = sent()
    at_approval = next(h for h in history if h.next == ("approval",))
    mid = history[len(history) // 2]
    replay_cfg = {**cfg, "configurable": {**cfg["configurable"], **mid.config["configurable"]}}
    replayed = app.invoke(None, replay_cfg, durability="sync")
    sent1 = sent()
    # Command(resume="reject") from that checkpoint would not do it: the approval node's earlier "approve" is a
    # saved pending write there, so LangGraph skips the node. A fork is update_state as if the node had answered.
    fork_cfg = app.update_state({**cfg, "configurable": {**cfg["configurable"], **at_approval.config["configurable"]}},
                                {"decision": "reject"}, as_node="approval")
    forked = app.invoke(None, {**cfg, "configurable": {**cfg["configurable"], **fork_cfg["configurable"]}},
                        durability="sync")
    fork_head = app.get_state(cfg)
    resumed_same = app.invoke(Command(resume="reject"), {**cfg, "configurable": {
        **cfg["configurable"], **at_approval.config["configurable"]}}, durability="sync")
    sent2 = sent()
    res = {
        "thread": tid, "seed": seed, "checkpoints_in_history": len(history), "final_step": final["step"],
        "final_report_ok": final.get("report") is not None,
        "replay_from_step": mid.values.get("step"), "replay_same_final_world": replayed["world"] == final["world"],
        "replay_deliveries": sent1 - sent0,
        "redelivered_keys": [r[0] for r in conn.execute("""select key from lg_sink where task_id = %s group by key
                                                           having count(*) > 1""", (tid,)).fetchall()],
        "fork_at_step": at_approval.values.get("step"), "fork_decision": "reject",
        "fork_same_final_state": all(forked[k] == final[k] for k in ("world", "toolbox", "report")),
        "fork_differs_in": [k for k in ("world", "toolbox", "report") if forked[k] != final[k]],
        "original_approval_result": _approval_result(app, cfg, history[0]),
        "fork_approval_result": _approval_result(app, cfg, fork_head),
        "resume_reject_from_old_checkpoint_changed_anything": any(
            resumed_same[k] != final[k] for k in ("world", "toolbox", "report")),
        "replay_and_fork_deliveries": sent2 - sent1 + (sent1 - sent0),
        "duplicate_effects": conn.execute("""select count(*) - count(distinct key) from lg_effects""").fetchone()[0],
        "current_state_is_last_run": app.get_state(cfg).values["toolbox"] == resumed_same["toolbox"],
        "checkpoints_after": len(list(app.get_state_history(cfg))),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "timetravel.json").write_text(json.dumps(res, indent=2) + "\n")
    return res


def _approval_result(app: Any, cfg: dict[str, Any], head: Any) -> Any:
    """What request_approval returned on the branch that ends at checkpoint ``head`` (walks parent links back)."""
    hist = {h.config["configurable"]["checkpoint_id"]: h for h in app.get_state_history(cfg)}
    cur = head
    while cur is not None:
        action = cur.values.get("action") or {}
        if action.get("tool") == "request_approval" and cur.next == ("model",):
            return (cur.values.get("last_result") or {}).get("value") or cur.values.get("last_result")
        cur = hist.get(cur.parent_config["configurable"]["checkpoint_id"]) if cur.parent_config else None
    return None


def summary() -> None:
    rows = [json.loads(p.read_text()) for p in sorted(OUT.glob("*.json")) if p.stem != "timetravel"]
    base = next((r for r in rows if r["scenario"] == "baseline"), None)
    cols = ["scenario", "durability", "tasks", "lost", "done_without_report", "duplicate_deliveries",
            "duplicate_effects", "kills", "pauses", "crashes_restarted", "resume_p50_s", "resume_p95_s", "wall_s",
            "throughput_tasks_per_s", "service_p50_s"]
    print("| " + " | ".join([*cols, "overhead_vs_baseline"]) + " |")
    print("|" + "---|" * (len(cols) + 1))
    for r in rows:
        over = (f"{r['wall_s'] / base['wall_s'] - 1:+.0%}" if base and r is not base else "")
        print("| " + " | ".join(str(r.get(c)) for c in cols) + f" | {over} |")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("scenario", choices=[*SCENARIOS, "all", "summary", "timetravel"])
    ap.add_argument("--tasks", type=int, default=100)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--timeout", type=float, default=600.0)
    a = ap.parse_args()
    if a.scenario == "summary":
        summary()
        return 0
    dsn = os.environ["HB_PG_DSN"]
    if a.scenario == "timetravel":
        print(json.dumps(timetravel(dsn)))
        return 0
    names = list(SCENARIOS) if a.scenario == "all" else [a.scenario]
    for n in names:
        r = run(dsn, SCENARIOS[n], a.tasks, a.workers, a.timeout)
        print(json.dumps({k: r[k] for k in ("scenario", "done", "lost", "duplicate_deliveries",
                                            "duplicate_effects", "resume_p50_s", "resume_p95_s", "wall_s")}),
              flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
