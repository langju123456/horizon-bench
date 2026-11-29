"""Swarm check with no model calls (reports/swarm/PLAN.md, step 1): the careful scripted policy's per-ticket plan
run as swarm workers, naive (parallel on the live state) vs merge (snapshots + optimistic merge), against the same
policy run as one agent. Dev seeds; judge v2.

    python scripts/swarm_scripted.py --seeds 30 --out reports/swarm/scripted.md
"""

from __future__ import annotations

import argparse
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from horizon_bench.env.rental_family import RENTAL
from horizon_bench.env.rental_policies import CarefulPolicy
from horizon_bench.family import EpisodeEnd
from horizon_bench.runner import Runner
from horizon_bench.spec import RunSpec
from horizon_bench.store import Store
from horizon_bench.swarm import PolicyWorker, Swarm

VARIANTS = ["rules_code", "rental_v2"]


def spec(i: int, policy: str) -> RunSpec:
    return RunSpec(run_id=f"sw-{policy}-{i}", batch="sw", family="rental", policy=policy, tools="rich", horizon=60,
                   seed=i, split="dev", seed_index=i, variants=VARIANTS)


def cup(verdict_metrics: dict) -> float:
    rows = verdict_metrics["per_ticket"]
    return sum(r["cup"] for r in rows) / max(1, len(rows))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--seeds", type=int, default=30)
    ap.add_argument("--parallel", type=int, default=4)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    out: dict[str, list[float]] = {"single": [], "naive": [], "merge": []}
    crit: dict[str, list[int]] = {"naive": [], "merge": []}
    total: dict[str, list[int]] = {"naive": [], "merge": []}
    finish: dict[str, list[int]] = {"single": [], "naive": [], "merge": []}
    conflicts = retries = merges = gave_up = 0
    for i in range(args.seeds):
        s1 = spec(i, "careful")
        v = Runner(Store(":memory:"), runs_dir=None).start(s1, CarefulPolicy(s1))
        out["single"].append(cup(v["metrics"]))
        finish["single"].append(v["finish_step"] or s1.horizon)
        for mode in ("naive", "merge"):
            s2 = spec(i, f"swarm-{mode}")
            pol = CarefulPolicy(s2)
            sw = Swarm(s2, mode, lambda tid, tries, p=pol: PolicyWorker(p, tid), max_parallel=args.parallel)
            end: EpisodeEnd = sw.run()
            j = RENTAL.judge(s2, sw.records, sw.world, end)
            out[mode].append(cup(j.metrics))
            finish[mode].append(end.finish_step or s2.horizon)
            crit[mode].append(sw.stats.critical_steps)
            total[mode].append(sw.stats.worker_calls)
            if mode == "merge":
                conflicts += sw.stats.conflicts_version + sw.stats.conflicts_replay
                retries += sw.stats.retries
                merges += sw.stats.merges
                gave_up += sw.stats.gave_up
    lines = ["# Swarm check with the careful scripted policy (no model calls)", "",
             f"Dev seeds 0-{args.seeds - 1}, rental, rules_code + rental_v2, horizon 60, at most {args.parallel} "
             "workers in parallel. CuP share = tickets done under policy / tickets, mean over seeds.", "",
             "| arm | CuP share (mean) | min | shift closed at step (mean) | critical steps (mean) | worker calls "
             "(mean) |", "| --- | --- | --- | --- | --- | --- |"]
    for arm in ("single", "naive", "merge"):
        c = f"{statistics.mean(crit[arm]):.1f}" if arm in crit else "—"
        t = f"{statistics.mean(total[arm]):.1f}" if arm in total else "—"
        lines.append(f"| {arm} | {statistics.mean(out[arm]):.3f} | {min(out[arm]):.3f} | "
                     f"{statistics.mean(finish[arm]):.1f} | {c} | {t} |")
    lines += ["", f"Merge arm: {merges} merges, {conflicts} conflicts, {retries} retries, {gave_up} given up.", "",
              "The single agent works one ticket at a time and closes the shift when no ticket is left; the swarm "
              "runs up to four workers at once, so its shift closes earlier and its critical steps (steps with at "
              "least one worker active) are fewer than its worker calls. A first version of this check found a merge "
              "bug: request_approval was not replayed, so approved repair orders were lost on commit (merge arm "
              "0.942 on seeds 0-9); it is replayed now.", ""]
    text = "\n".join(lines)
    if args.out:
        Path(args.out).write_text(text)
    print(text)


if __name__ == "__main__":
    main()
