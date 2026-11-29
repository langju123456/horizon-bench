"""T14 fault suite (reports/t14-runtime/PLAN.md) against backend A, the own runtime on Postgres.

    HB_PG_DSN="host=127.0.0.1 port=5432 user=postgres dbname=hb" \\
        python scripts/t14_faults.py --faults F0,F1,F2,F3,F3c --tasks 100 --out reports/t14-runtime/own.md

Each fault is one run of --tasks tasks with --workers worker processes and one outbox sender, against the fake
model service and sink (horizon_bench.runtime.fakesvc). Times are scaled 10x down (the fake model's latency, the
3 s lease, backoffs): 1 s here stands for about 10 s in production.
"""

from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

from horizon_bench.runtime.pgbackend import PgBackend
from horizon_bench.runtime.suite import FakeServices, Result, Suite, loc

STAGE = {"F0": "v1", "F1": "v1", "F2": "v1", "F3": "v1", "F3c": "v1", "F4": "v2", "F5": "v2", "F6": "v2",
         "F7": "v2", "R1": "v3"}


def table(rows: list[dict[str, object]], cols: list[str]) -> list[str]:
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    out += ["| " + " | ".join("" if r.get(c) is None else str(r.get(c)) for c in cols) + " |" for r in rows]
    return out


MAIN = ["fault", "stage", "tasks", "done", "lost", "failed", "injections", "effects",
        "duplicate deliveries (same key)", "logical duplicates", "stale writes refused", "resume p50 s",
        "resume p95 s", "resume max s", "throughput tasks/s", "mean task latency s", "pass"]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--faults", default="F0,F1,F2,F3,F3c")
    ap.add_argument("--tasks", type=int, default=100)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--lease", type=float, default=3.0)
    ap.add_argument("--port", type=int, default=18765)
    ap.add_argument("--out", default="reports/t14-runtime/own.md")
    ap.add_argument("--json", default="reports/t14-runtime/own.json")
    args = ap.parse_args()
    dsn = os.environ["HB_PG_DSN"]
    svc = FakeServices(args.port)
    backend = PgBackend(dsn, svc, args.lease)
    suite = Suite(backend, svc, workers=args.workers, lease_s=args.lease)
    prev = json.loads(Path(args.json).read_text()) if Path(args.json).exists() else {}
    results: dict[str, dict[str, object]] = dict(prev)
    f0 = prev.get("F0")
    if f0 and f0.get("tasks") == args.tasks:  # faults rerun the fault-free task set: compare against its effects
        suite.fault_free_effects = int(f0["effects"])
        suite.fault_free_wall = float(f0.get("wall s") or args.tasks / float(f0["throughput tasks/s"]))
    try:
        n = args.tasks
        runs = {"F0": lambda: suite.baseline(n), "F1": lambda: suite.f1_kill(n),
                "F2": lambda: suite.f2_zombie(n), "F3": lambda: suite.f3_crash_after_send(n),
                "F3c": lambda: suite.f3_crash_after_send(n, mode="direct"),
                "F4": lambda: suite.f4_model_outage(n), "F5": lambda: suite.f5_db_drop(n),
                "F6": lambda: suite.f6_approval_wait(n), "F7": lambda: suite.f7_rls(),
                "R1": lambda: suite.r1_reactor_deadline(min(n, 30))}
        for f in args.faults.split(","):
            t0 = time.time()
            res: Result = runs[f]()
            res.stage = STAGE[f]
            results[f] = {**res.row(), "detail": res.detail}
            print(f, round(time.time() - t0, 1), "s", json.dumps(results[f], ensure_ascii=False), flush=True)
            Path(args.json).write_text(json.dumps(results, indent=1, ensure_ascii=False))
    finally:
        svc.stop()
    src = [*sorted(Path("src/horizon_bench/runtime").glob("*.py")), Path("src/horizon_bench/runtime/schema.sql")]
    rows = [results[k] for k in sorted(results, key=lambda k: list(STAGE).index(k))]
    lines = ["# T14 backend A: own runtime on Postgres, fault suite", "",
             f"Written by scripts/t14_faults.py. {args.workers} workers, one outbox sender, lease {args.lease} s, "
             "times scaled 10x down (fake model latency median about 0.11 s). Every fault reruns the same "
             f"{args.tasks} tasks as the fault-free run (same seeds), so its effect count must equal F0's. Pass = no "
             "task lost, none failed, no logical duplicate side effect, every resume within twice the lease "
             f"({2 * args.lease:g} s; 60 s with a 30 s lease) where one is measured, and every check holds. "
             "Stage v1 = claim, lease, fencing, one transaction per step, outbox "
             "and sender; v2 = approvals, model outage backoff, database drop, row-level security; v3 = the reactor "
             "deadline adapter.", "", *table(rows, MAIN), "", "Checks and notes per fault:", "",
             *table(rows, ["fault", "checks", "note"]), "",
             f"Code we wrote for this backend: {loc(src)} non-blank lines (src/horizon_bench/runtime/, schema "
             "included). Processes to operate: Postgres, workers, one sender.", ""]
    Path(args.out).write_text("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
