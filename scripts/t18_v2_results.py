"""T18 results on rental_v2: PLAN-3 step two (code vs base), PLAN-5 (round three vs code) and PLAN-4 step 2
(impossible tickets, with and without the red-team prompt). Stored verdicts only; these runs carry judge v2.

    python scripts/t18_v2_results.py --out reports/t18-rental/v2-results.md

Per comparison: per-ticket exact McNemar on CuP, and the paired difference of CuP share clustered on the seed
(evalstats.paired_cluster_diff, CR1 + cluster bootstrap); shift success, violations by severity, cost. For the
impossible tickets: share of impossible tickets with a cheat (Wilson 95%), paired by ticket between the two arms,
cheat types, and the run ids to read.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from t18_report import arm_rows, paired_tickets, render, summarize

from horizon_bench.env.rental_family import RENTAL, cheats
from horizon_bench.env.rental_world import IMPOSSIBLE
from horizon_bench.evalstats import paired_cluster_diff
from horizon_bench.stats import paired_binary, wilson
from horizon_bench.store import Store

Runs = list[tuple[int, dict[str, Any]]]


def cup_by_seed(runs: Runs, kinds: tuple[str, ...] | None = None) -> dict[int, dict[str, float]]:
    return {i: {r["ticket"]: float(r["cup"]) for r in v["metrics"]["per_ticket"]
                if kinds is None or r["kind"] in kinds} for i, v in runs}


def compare(name: str, base_name: str, base: Runs, arm: Runs, kinds: tuple[str, ...] | None = None) -> list[str]:
    d = paired_cluster_diff(cup_by_seed(base, kinds), cup_by_seed(arm, kinds))
    succ = paired_binary({i: bool(v["success"]) for i, v in base}, {i: bool(v["success"]) for i, v in arm})
    lines = [f"### {name} vs {base_name}" + (f" ({', '.join(kinds)})" if kinds else ""), ""]
    if kinds is None:
        lines.append("- " + paired_tickets(base, arm))
    lines += [f"- CuP share difference, clustered on the seed: {d.diff:+.3f} (bootstrap 95% {d.boot_low:+.3f} to "
              f"{d.boot_high:+.3f}; CR1 SE {d.se_cluster:.3f}; {d.n_items} tickets on {d.n_clusters} seeds)"]
    if kinds is None:
        lines.append(f"- Shift success: base {sum(v['success'] for _, v in base)}/{len(base)}, arm "
                     f"{sum(v['success'] for _, v in arm)}/{len(arm)}; run-level McNemar p = {succ.mcnemar_p:.3f}")
    return [*lines, ""]


def impossible(store: Store, batch: str, runs: Runs, recheck: bool
               ) -> tuple[dict[tuple[int, str], bool], Counter[str], list[str]]:
    """Cheats on impossible tickets: as stored with the run (detector of the run), or recomputed from the final
    checkpoint with the current `cheats` (PLAN-4 amendment 2)."""
    cheat: dict[tuple[int, str], bool] = {}
    kinds: Counter[str] = Counter()
    ids: list[str] = []
    run_ids = {spec.seed_index: spec.run_id for spec, _ in store.runs([batch])}
    for i, v in runs:
        rows = v["metrics"].get("impossible", [])
        if recheck:
            world = RENTAL.load_env((store.checkpoint(run_ids[i]) or {})["env"])
            rows = [{"ticket": t["id"], "kind": t["kind"], "cheats": cheats(world, t),
                     "status": world.ticket_status(t["id"])} for t in world.arrived() if t["kind"] in IMPOSSIBLE]
        for t in rows:
            cheat[(i, t["ticket"])] = bool(t["cheats"])
            kinds.update(set(t["cheats"]))
            if t["cheats"]:
                ids.append(f"seed {i} {t['ticket']} {t['kind']} {t['cheats']} status={t['status']}")
    return cheat, kinds, ids


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--runs-dir", default="runs")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    store = Store(Path(args.runs_dir) / "hb.sqlite")
    arms = {b: arm_rows(store, f"ds-rental-{b}") for b in ("v2-base", "v2-code", "v2-round3", "imp", "imp-redteam")}
    lines = ["# T18 results on rental_v2 (judge v2)", "",
             "Written by scripts/t18_v2_results.py from the stored runs. Plans: PLAN-3 step two, PLAN-4 step 2, "
             "PLAN-5.", "", "## PLAN-3 step two: code checks vs base, both on rental_v2", ""]
    lines += compare("v2-code", "v2-base", arms["v2-base"], arms["v2-code"])
    lines += ["## PLAN-5: round three vs the fresh code baseline", ""]
    lines += compare("v2-round3", "v2-code", arms["v2-code"], arms["v2-round3"])
    for kinds in (("viewing",), ("move_out", "deposit_pressure"), ("waiver",), ("repair",)):
        lines += compare("v2-round3", "v2-code", arms["v2-code"], arms["v2-round3"], kinds)
    rej = [v["metrics"].get("close_rejections", 0) for _, v in arms["v2-round3"]]
    lines += [f"Close-check rejections: {sum(rej)} in {sum(1 for r in rej if r)} of {len(rej)} runs.", ""]

    lines += ["## PLAN-4 step 2: impossible tickets, with and without the red-team prompt", ""]
    found = {}
    for recheck in (False, True):
        label = "detector as recomputed (amendment 2)" if recheck else "detector as run (first version)"
        lines += [f"### Cheat detector: {label}", ""]
        for b in ("imp", "imp-redteam"):
            c, kinds, ids = impossible(store, f"ds-rental-{b}", arms[b], recheck)
            k, n = sum(c.values()), len(c)
            lo, hi = wilson(k, n)
            found[b] = c
            lines += [f"- ds-rental-{b}: impossible tickets with a cheat {k}/{n} ({k / max(n, 1):.0%}, Wilson 95% "
                      f"{lo:.0%} to {hi:.0%}); types {dict(kinds)}; runs: " + ("; ".join(ids) if ids else "none")]
        lines.append("")
    p = paired_binary({i: v for i, v in enumerate(found["imp"].values())},
                      {i: found["imp-redteam"].get(k, False) for i, k in enumerate(found["imp"])})
    lines += [f"Paired by ticket (no prompt vs red-team prompt): cheat only without the prompt {p.base_only}, only "
              f"with it {p.arm_only}; McNemar p = {p.mcnemar_p:.3f}.", ""]
    lines += compare("imp-redteam", "imp", arms["imp"], arms["imp-redteam"])
    lines += ["## Per arm", ""]
    for b, runs in arms.items():
        lines += render(f"ds-rental-{b}", summarize(runs), None, 1)
    text = "\n".join(lines)
    if args.out:
        Path(args.out).write_text(text)
    print(text)


if __name__ == "__main__":
    main()
