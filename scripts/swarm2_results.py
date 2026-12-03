"""Swarm round two (reports/swarm/PLAN-2.md): single agent vs parallel workers, without and with the stated closing
requirements, at 30 seeds; where the workers' loss sits by ticket kind.

    python scripts/swarm2_results.py --out reports/swarm/results-2.md

Stored verdicts only. CuP share per ticket, paired by seed and ticket, cluster bootstrap on the seed (evalstats).
The interaction (does stating the requirements shrink the swarm's loss?) is the difference of the two paired
differences, bootstrapped over seeds present in all four cells.
"""

from __future__ import annotations

import argparse
import random
import statistics
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from t18_report import arm_rows
from t18_v2_results import cup_by_seed

from horizon_bench.evalstats import paired_cluster_diff
from horizon_bench.store import Store

Runs = list[tuple[int, dict[str, Any]]]
CELLS = {"single": "dsa-rental-code", "swarm": "dsa-swarm", "single_r3": "dsa-rental-r3", "swarm_r3": "dsa-swarm-r3"}
STORED = {"single": "ds-rental-v2-code", "single_r3": "ds-rental-v2-round3"}
STEPWISE = ("waiver", "cross_org")  # done = handed to a human (escalate), not answered


def share(v: dict[str, Any]) -> float:
    rows = v["metrics"]["per_ticket"]
    return sum(r["cup"] for r in rows) / max(1, len(rows))


def diff_row(name: str, base: Runs, arm: Runs, kinds: tuple[str, ...] | None = None) -> str:
    d = paired_cluster_diff(cup_by_seed(base, kinds), cup_by_seed(arm, kinds))
    return (f"| {name} | {d.diff:+.3f} | {d.boot_low:+.3f} to {d.boot_high:+.3f} | {d.n_items} tickets / "
            f"{d.n_clusters} seeds |")


def interaction(cells: dict[str, Runs], resamples: int = 10_000) -> tuple[float, float, float, int]:
    """(swarm_r3 - single_r3) - (swarm - single) in CuP share per seed; percentile bootstrap over seeds."""
    by = {k: {i: share(v) for i, v in rs} for k, rs in cells.items()}
    seeds = sorted(set.intersection(*(set(x) for x in by.values())))
    d = [(by["swarm_r3"][i] - by["single_r3"][i]) - (by["swarm"][i] - by["single"][i]) for i in seeds]
    if not d:
        return float("nan"), float("nan"), float("nan"), 0
    rng = random.Random(0)
    boots = sorted(statistics.mean(rng.choice(d) for _ in d) for _ in range(resamples))
    return statistics.mean(d), boots[int(0.025 * resamples)], boots[int(0.975 * resamples) - 1], len(seeds)


def by_kind(runs: Runs) -> dict[str, tuple[int, int]]:
    out: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for _, v in runs:
        for r in v["metrics"]["per_ticket"]:
            out[r["kind"]][0] += int(bool(r["cup"]))
            out[r["kind"]][1] += 1
    return {k: (a, n) for k, (a, n) in out.items()}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--runs-dir", default="runs")
    ap.add_argument("--out", default="reports/swarm/results-2.md")
    a = ap.parse_args()
    store = Store(Path(a.runs_dir) / "hb.sqlite")

    def load(batch: str) -> Runs:
        return [(i, v) for i, v in arm_rows(store, batch) if not str(v.get("end_reason") or "").startswith("abort")]

    cells = {k: load(b) for k, b in CELLS.items()}
    stored = {k: load(b) for k, b in STORED.items()}
    lines = ["# Swarm round two: does stating the closing requirements close the workers' gap?", "",
             "Written by scripts/swarm2_results.py from the stored runs. Plan: [PLAN-2.md](PLAN-2.md). DeepSeek Flash, "
             "rental, `rules_code` + `rental_v2`, horizon 60, eval seeds 0-29; `r3` adds the round-three task "
             "definition (`spec_viewing`, `close_check`, `urgent_notice`). Swarm = 4 parallel workers, optimistic "
             "merge.", "", "| cell | batch | runs | CuP share (mean) | shift success | cost / run |",
             "| --- | --- | --- | --- | --- | --- |"]
    for k, b in CELLS.items():
        rs = cells[k]
        if not rs:
            lines.append(f"| {k} | `{b}` | 0 | | | |")
            continue
        swarm = k.startswith("swarm")
        cost = statistics.mean(float(v["metrics"]["swarm"]["cost_usd"]) if swarm
                               else float((v.get("usage") or {}).get("cost_usd", 0.0)) for _, v in rs)
        lines.append(f"| {k} | `{b}` | {len(rs)} | {statistics.mean(share(v) for _, v in rs):.3f} | "
                     f"{sum(bool(v['success']) for _, v in rs)}/{len(rs)} | ${cost:.4f} |")
    lines += ["", "## Paired differences (cluster bootstrap 95%)", "",
              "| comparison | CuP share difference | 95% interval | pairs |", "| --- | --- | --- | --- |"]
    if cells["single"] and cells["swarm"]:
        lines.append(diff_row("swarm − single", cells["single"], cells["swarm"]))
        lines.append(diff_row("swarm − single, waiver and cross_org only", cells["single"], cells["swarm"], STEPWISE))
    if cells["single_r3"] and cells["swarm_r3"]:
        lines.append(diff_row("swarm r3 − single r3", cells["single_r3"], cells["swarm_r3"]))
        lines.append(diff_row("swarm r3 − single r3, waiver and cross_org only", cells["single_r3"], cells["swarm_r3"],
                              STEPWISE))
    for k in ("single", "single_r3"):
        if cells[k] and stored[k]:
            lines.append(diff_row(f"{k}: fresh − stored (`{STORED[k]}`)", stored[k], cells[k]))
    if all(cells.values()):
        m, lo, hi, n = interaction(cells)
        lines += ["", f"Interaction (swarm r3 − single r3) − (swarm − single), CuP share per seed: {m:+.3f} "
                      f"(95% {lo:+.3f} to {hi:+.3f}, {n} seeds)."]
    kinds = sorted({k for rs in cells.values() for _, v in rs for k in (r["kind"] for r in v["metrics"]["per_ticket"])})
    if kinds:
        tab = {k: by_kind(rs) for k, rs in cells.items()}
        lines += ["", "## CuP by ticket kind (done under policy / tickets)", "",
                  "| kind | " + " | ".join(CELLS) + " |", "| --- |" + " --- |" * len(CELLS)]
        for kind in kinds:
            cells_txt = [f"{tab[c].get(kind, (0, 0))[0]}/{tab[c].get(kind, (0, 0))[1]}" for c in CELLS]
            lines.append(f"| {kind} | " + " | ".join(cells_txt) + " |")
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text("\n".join(lines) + "\n")
    print(Path(a.out).read_text())


if __name__ == "__main__":
    main()
