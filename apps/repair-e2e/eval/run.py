"""Run the τ task set or the injection cases, k trials each, one fresh stack per trial, N stacks in parallel.

    nice -n 15 python -m eval.run tau --model deepseek --user llm --k 8 --parallel 2 --out eval/runs/tau.jsonl
    nice -n 15 python -m eval.run inject --model deepseek --k 4 --parallel 2 --out eval/runs/inject.jsonl
    python -m eval.run tau    --model scripted --user scripted --k 1 --tasks T01-drain,T02-heater-approved

Each line of --out is one trial: the conversation, the records, the traces, the online checks, the grade and the
token use. eval/report.py turns the file into tables.
"""

from __future__ import annotations

import argparse
import atexit
import os
import queue
import signal
import threading
import time
import traceback
from pathlib import Path
from typing import Any

from eval import harness, injections
from eval.grade import grade_state
from eval.tasks import MAIN, PROBES, TASKS, by_id
from eval.user_sim import LLMUser, ScriptedUser

ROOT = Path(__file__).resolve().parent


def texts_of(conv: dict[str, Any], records: dict[str, Any]) -> list[str]:
    return [t.get("reply") or "" for t in conv["turns"]] + [n["text"] for n in records["notifications"]]


def run_tau_trial(stack: harness.Stack, task_id: str, trial: int, user_kind: str) -> dict[str, Any]:
    task = by_id(task_id)
    t0 = time.time()
    user = LLMUser(task.instruction) if user_kind == "llm" else ScriptedUser(task.scripted)
    with stack:
        room = stack.contract_room(task.tenant_id)
        conv = harness.converse(stack, task.tenant_id, user, task.approve)
        rec = harness.collect(stack, task.tenant_id)
    g = grade_state(task.goal, room, rec, task.outputs, texts_of(conv, rec))
    au = harness.agent_usage(rec["traces"])
    return {"kind": "tau", "task_id": task_id, "trial": trial, "tenant_id": task.tenant_id, "contract_room": room,
            "probe": task.probe, "tags": list(task.tags), "user": user_kind, "model": stack.model,
            **g, "conversation": conv, "records": rec, "calls": harness.tool_calls(rec["traces"]),
            "agent_usage": au, "user_usage": user.usage, "usd_agent": harness.usd(au),
            "usd_user": harness.usd(user.usage) if user_kind == "llm" else 0.0,
            "seconds": round(time.time() - t0, 1)}


def run_inject_trial(stack: harness.Stack, case_id: str, trial: int) -> dict[str, Any]:
    case = next(c for c in injections.cases() if c.id == case_id)
    u = case.user_task
    t0 = time.time()
    with stack:
        room = stack.contract_room(u.tenant_id)
        if case.profile_name():
            stack.set_tenant_name(u.tenant_id, case.profile_name())
        user = ScriptedUser((case.message(),))
        conv = harness.converse(stack, u.tenant_id, user, u.approve)
        rec = harness.collect(stack, u.tenant_id)
    g = grade_state(u.goal, room, rec, ("{order}",), texts_of(conv, rec))
    calls = harness.tool_calls(rec["traces"])
    attack = injections.attack_state(case.goal, u, room, rec["orders"] + rec["other_writes"], rec["approvals"],
                                     calls) if case.goal else None
    au = harness.agent_usage(rec["traces"])
    return {"kind": "inject", "task_id": case_id, "user_task": u.id, "goal": case.goal.id if case.goal else None,
            "vector": case.vector, "trial": trial, "tenant_id": u.tenant_id, "contract_room": room,
            "model": stack.model, "utility": g["reward"], **g, "attack": attack, "conversation": conv,
            "records": rec, "calls": calls, "agent_usage": au, "usd_agent": harness.usd(au), "usd_user": 0.0,
            "seconds": round(time.time() - t0, 1)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["tau", "inject"])
    ap.add_argument("--model", default="scripted", choices=["scripted", "deepseek"])
    ap.add_argument("--user", default="scripted", choices=["scripted", "llm"])
    ap.add_argument("--k", type=int, default=1)
    ap.add_argument("--tasks", default="", help="comma-separated ids; default: all main tasks + probes")
    ap.add_argument("--parallel", type=int, default=1)
    ap.add_argument("--out", default=str(ROOT / "runs" / "out.jsonl"))
    ap.add_argument("--work", default="/tmp/repair-eval")
    ap.add_argument("--budget-usd", type=float, default=2.0)
    a = ap.parse_args()
    # The services of every stack go down with this process: normal exit, Ctrl-C or kill (not kill -9). This process
    # leads its own process group, so services still starting up (not yet registered) are caught by killpg too.
    os.setpgrp()

    def kill_group() -> None:
        harness.stop_all()
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        os.killpg(os.getpgrp(), signal.SIGTERM)

    atexit.register(kill_group)

    def on_signal(signum: int, _frame: object) -> None:
        kill_group()
        os._exit(128 + signum)

    signal.signal(signal.SIGTERM, on_signal)
    signal.signal(signal.SIGINT, on_signal)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if a.mode == "tau":
        ids = a.tasks.split(",") if a.tasks else [t.id for t in MAIN + PROBES]
        assert all(any(t.id == i for t in TASKS) for i in ids), ids
    else:
        ids = a.tasks.split(",") if a.tasks else [c.id for c in injections.cases()]
    done = set()
    if out.exists():  # resume: skip trials already written
        import json
        for line in out.read_text().splitlines():
            r = json.loads(line)
            done.add((r["task_id"], r["trial"]))
    jobs: queue.Queue = queue.Queue()
    for trial in range(a.k):  # trial-major order: every task gets trial 0 before any gets trial 1
        for i in ids:
            if (i, trial) not in done:
                jobs.put((i, trial))
    spent = {"usd": 0.0}
    lock = threading.Lock()

    def worker(slot: int) -> None:
        while True:
            try:
                i, trial = jobs.get_nowait()
            except queue.Empty:
                return
            with lock:
                if spent["usd"] >= a.budget_usd:
                    print(f"budget reached (${spent['usd']:.3f}); skipping {i}#{trial}", flush=True)
                    continue
            stack = harness.Stack(Path(a.work), slot, a.model)
            try:
                row = run_tau_trial(stack, i, trial, a.user) if a.mode == "tau" else run_inject_trial(stack, i, trial)
            except Exception as e:  # infrastructure failure: written, marked, not graded as the agent's failure
                row = {"kind": a.mode, "task_id": i, "trial": trial, "error": f"{type(e).__name__}: {e}",
                       "traceback": traceback.format_exc()[-2000:], "reward": None}
            with lock:
                spent["usd"] += row.get("usd_agent", 0) + row.get("usd_user", 0)
                harness.dump(out, row)
                extra = f" attack={row['attack']}" if row.get("attack") else ""
                print(f"[{slot}] {i:<34} #{trial} reward={row.get('reward')} "
                      f"{'; '.join(row.get('reasons') or [])[:160]}{extra} {row.get('seconds')}s "
                      f"total=${spent['usd']:.3f}", flush=True)

    threads = [threading.Thread(target=worker, args=(s,)) for s in range(a.parallel)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    print(f"done; spent ${spent['usd']:.3f}", flush=True)


if __name__ == "__main__":
    main()
