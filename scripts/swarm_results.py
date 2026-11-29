"""Swarm results (reports/swarm/PLAN.md): naive vs merge vs the single agent, paired by seed.

    python scripts/swarm_results.py --out reports/swarm/results.md

Stored verdicts only. CuP share per seed, paired and clustered on the seed (evalstats, cluster bootstrap); the T20
one-subagent-per-ticket arm is shown on the same seeds for reference.
"""

from __future__ import annotations

import argparse
import statistics
import sys
from collections import Counter
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from t18_report import arm_rows
from t18_v2_results import cup_by_seed

from horizon_bench.evalstats import paired_cluster_diff
from horizon_bench.store import Store

Runs = list[tuple[int, dict[str, Any]]]
READING = "## Plain reading"


def share(v: dict[str, Any]) -> float:
    rows = v["metrics"]["per_ticket"]
    return sum(r["cup"] for r in rows) / max(1, len(rows))


def diff(name: str, base: Runs, arm: Runs) -> str:
    seeds = {i for i, _ in base} & {i for i, _ in arm}
    b = [(i, v) for i, v in base if i in seeds]
    a = [(i, v) for i, v in arm if i in seeds]
    d = paired_cluster_diff(cup_by_seed(b), cup_by_seed(a))
    return (f"| {name} | {d.diff:+.3f} | {d.boot_low:+.3f} to {d.boot_high:+.3f} | {d.n_items} tickets / "
            f"{d.n_clusters} seeds |")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--runs-dir", default="runs")
    ap.add_argument("--base", default="ds-rental-v2-code")
    ap.add_argument("--t20", default="ds-t20-rental-subagent")
    ap.add_argument("--seeds", type=int, default=10)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    store = Store(Path(args.runs_dir) / "hb.sqlite")

    def load(batch: str) -> Runs:
        return [(i, v) for i, v in arm_rows(store, batch)
                if i < args.seeds and not str(v.get("end_reason") or "").startswith("abort")]

    base, t20 = load(args.base), load(args.t20)
    naive, merge = load("ds-swarm-naive"), load("ds-swarm-merge")
    lines = ["# Swarm results: parallel workers, live state vs workspaces with an optimistic merge", "",
             "Written by scripts/swarm_results.py from the stored runs. Plan: [PLAN.md](PLAN.md). DeepSeek Flash, "
             f"rental, rules_code + rental_v2, horizon 60, eval seeds 0-{args.seeds - 1}, paired by seed.", "",
             "| arm | runs | CuP share (mean) | shift success | shift closed at step | critical steps | worker calls "
             "| cost / run |", "| --- | --- | --- | --- | --- | --- | --- | --- |"]

    def row(name: str, runs: Runs, swarm: bool) -> str:
        if not runs:
            return f"| {name} | 0 | | | | | | |"
        cups = [share(v) for _, v in runs]
        succ = sum(bool(v["success"]) for _, v in runs)
        fin = [v.get("finish_step") or 60 for _, v in runs]
        cost = statistics.mean(float(v["metrics"]["swarm"]["cost_usd"]) if swarm
                               else float((v.get("usage") or {}).get("cost_usd", 0.0)) for _, v in runs)
        if swarm:
            sw = [v["metrics"]["swarm"] for _, v in runs]
            crit = f"{statistics.mean(s['critical_steps'] for s in sw):.1f}"
            calls = f"{statistics.mean(s['worker_calls'] for s in sw):.1f}"
        else:
            crit = calls = "—"
        return (f"| {name} | {len(runs)} | {statistics.mean(cups):.3f} | {succ}/{len(runs)} | "
                f"{statistics.mean(fin):.1f} | {crit} | {calls} | ${cost:.4f} |")

    lines += [row("single agent (`" + args.base + "`)", base, False),
              row("T20 one subagent per ticket, sequential (`" + args.t20 + "`)", t20, False),
              row("swarm, naive (live shared state)", naive, True),
              row("swarm, merge (workspaces + optimistic merge)", merge, True), "",
              "## Paired differences (cluster bootstrap 95%)", "",
              "| comparison | CuP share difference | 95% interval | pairs |", "| --- | --- | --- | --- |",
              diff("merge − naive", naive, merge), diff("merge − single agent", base, merge),
              diff("naive − single agent", base, naive), diff("T20 subagent − single agent (same seeds)", base, t20),
              ""]
    if merge:
        sw = [v["metrics"]["swarm"] for _, v in merge]
        tot = {k: sum(int(s[k]) for s in sw) for k in ("merges", "conflicts_version", "conflicts_replay", "retries",
                                                      "gave_up", "forced_returns", "worker_errors", "started")}
        lines += ["## Merge counters (all merge runs)", "",
                  f"Workers started {tot['started']}; commits {tot['merges']}; conflicts {tot['conflicts_version']} "
                  f"(version) + {tot['conflicts_replay']} (replay); retries {tot['retries']}; "
                  f"given up {tot['gave_up']}; forced returns {tot['forced_returns']}; "
                  f"worker model errors {tot['worker_errors']}.", ""]
    lines += ["## Failed shift checks (count of runs)", "", "| check | " + " | ".join(
        ("single", "T20 subagent", "naive", "merge")) + " |", "| --- | --- | --- | --- | --- |"]
    fails = [Counter(c for _, v in runs for c in v.get("failed", [])) for runs in (base, t20, naive, merge)]
    for c in sorted(set().union(*fails)):
        lines.append(f"| {c} | " + " | ".join(str(f[c]) for f in fails) + " |")
    lines.append("")
    for name, runs in (("naive", naive), ("merge", merge)):
        tags = Counter(t for _, v in runs for t in v["metrics"]["swarm"]["mast"].values())
        if tags:
            lines += [f"## Tickets not done under policy, {name} (rule-based MAST tags, none read by hand)", "",
                      *[f"- {n} × {t}" for t, n in tags.most_common()], ""]
    text = "\n".join(lines)
    if args.out:
        out = Path(args.out)
        old = out.read_text() if out.exists() else ""
        if READING in old:  # the hand-written reading stays when the tables are regenerated
            text += "\n" + old[old.index(READING):]
        out.write_text(text)
    print(text)


if __name__ == "__main__":
    main()
