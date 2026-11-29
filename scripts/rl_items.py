"""Item informativeness of the rental tickets in the stored runs (IRT, tinyBenchmarks-style), no model calls.

    python scripts/rl_items.py --out reports/rl-env/items.md

Respondents are batches (arms and their repeats). Items are tickets, keyed by (seed index, request type, room, text),
since worlds are deterministic per seed. Grades are judge v2: re-scored exactly for batches made before rental_v2
(scripts/t18_rescore.py), as stored for the rest.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from t18_rescore import rescore_run

from horizon_bench.env.rental_family import RENTAL
from horizon_bench.items import (
    assess,
    by_template,
    informative_set,
    mix_density,
    proposed_mix,
    runs_saved,
    seed_density,
    template_of,
    top_templates,
)
from horizon_bench.store import Store

Z = 1.959964 + 0.841621  # two-sided 5%, 80% power


def runs_for_mde(disc: float, delta: float, tickets: float, share: float) -> float:
    """Runs needed to detect a paired difference `delta` on informative items (discordance `disc` there), when a share
    `share` of a shift's tickets is informative (McNemar, normal approximation, clustering ignored)."""
    if delta <= 0 or disc <= 0 or share <= 0:
        return math.nan
    return (Z * Z * disc) / (delta * delta) / (tickets * share)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--runs-dir", default="runs")
    ap.add_argument("--out", default=None)
    ap.add_argument("--json", default=None)
    args = ap.parse_args()
    store = Store(Path(args.runs_dir) / "hb.sqlite")
    batches = [b for (b,) in store.db.execute(
        "SELECT DISTINCT batch FROM runs WHERE status = 'done' AND batch LIKE 'ds-rental-%' ORDER BY batch")]
    responses: dict[tuple[Any, ...], dict[str, int]] = defaultdict(dict)
    templates: dict[tuple[Any, ...], str] = {}
    tickets_per_run: list[int] = []
    for b in batches:
        for spec, v in store.runs([b]):
            if "rental_v2" not in spec.variants:
                code = bool({"rules_code", "rules_approval"} & set(spec.variants))
                v = rescore_run(store, spec.run_id, v, code, [], Counter())
            cp = store.checkpoint(spec.run_id)
            if cp is None:
                continue
            world = RENTAL.load_env(cp["env"])
            rows = v["metrics"]["per_ticket"]
            tickets_per_run.append(len(rows))
            for row in rows:
                t = world.ticket(row["ticket"])
                if t is None:
                    continue
                key = (spec.seed_index, t["kind"], t.get("room_id"), t["text"])
                responses[key][b] = int(bool(row["cup"]))
                templates[key] = template_of(t["kind"], t.get("expect") or {})
    fits, theta = assess(dict(responses), templates)
    flags = Counter(f.flag for f in fits)
    saved = runs_saved(fits)
    tpr = sum(tickets_per_run) / max(1, len(tickets_per_run))
    # discordance between the two main arms on informative items, for the MDE arithmetic
    inf = {f.item for f in fits if f.flag == "informative"}
    pair = [(r.get("ds-rental-base"), r.get("ds-rental-code")) for k, r in responses.items() if k in inf]
    pair = [(x, y) for x, y in pair if x is not None and y is not None]
    disc = sum(x != y for x, y in pair) / max(1, len(pair))
    lines = ["# Rental tickets: which ones separate agents (IRT, tinyBenchmarks-style)", "",
             "Written by scripts/rl_items.py from the stored runs, judge v2, no model calls. Respondents are batches "
             f"({len(theta)} with both outcomes on some item, {len(batches)} in all); items are tickets keyed by seed, "
             f"type, room and text ({len(fits)} items, {sum(len(r) for r in responses.values())} responses). "
             "2PL fitted by joint maximum likelihood with a small ridge penalty.", "",
             "| flag | items | share |", "| --- | --- | --- |"]
    for flag in ("informative", "low_info", "always_pass", "always_fail"):
        lines.append(f"| {flag} | {flags.get(flag, 0)} | {flags.get(flag, 0) / max(1, len(fits)):.0%} |")
    lines += ["", "## Abilities (theta, centred on 0)", "", "| batch | theta |", "| --- | --- |"]
    lines += [f"| {b} | {t:+.2f} |" for b, t in sorted(theta.items(), key=lambda bt: -bt[1])]
    lines += ["", "## Per template (request type and trap)", "",
              "| template | items | pass rate | informative share | mean information |",
              "| --- | --- | --- | --- | --- |"]
    lines += [f"| {r['template']} | {r['items']} | {r['pass_rate']:.0%} | {r['informative_share']:.0%} | "
              f"{r['mean_info']:.3f} |" for r in by_template(fits)]
    mix = proposed_mix(fits)
    lines += ["", "## Proposed generator mix (weight proportional to mean information)", ""]
    lines += [f"- {t}: {w:.0%}" for t, w in sorted(mix.items(), key=lambda tw: -tw[1])]
    top = informative_set(fits, 100)
    lines += ["", f"## Informative evaluation set: the top {len(top)} items by information", "",
              "Kinds in it: " + ", ".join(f"{k} {n}" for k, n in Counter(f.template.split('[')[0] for f in top)
                                          .most_common()) + "."]
    share = saved["informative_share"]
    seeds = seed_density(fits)
    half = seeds[: max(1, len(seeds) // 2)]
    seed_share = sum(a for _, a, _ in half) / max(1, sum(n for _, _, n in half))
    options = {"today's mix": share, "generator re-weighted by information": mix_density(fits, mix),
               "even mix of the 6 most informative templates": mix_density(fits, top_templates(fits)),
               "densest half of the seeds": seed_share}
    lines += ["", "## Runs saved for a target minimum detectable effect", "",
              f"Tickets per shift now: {tpr:.1f}. Discordance between ds-rental-base and ds-rental-code on informative "
              f"items: {disc:.2f} (over {len(pair)} shared items). Paired McNemar, 5% two-sided, 80% power, "
              "clustering ignored (first order). Informativeness belongs to the item (a seed's ticket) more than to "
              "its template, so the achievable share depends on how tickets are chosen:", "",
              "| how shifts are built | informative share | runs for 5% | runs for 10% | runs saved |",
              "| --- | --- | --- | --- | --- |"]
    for name, dens in options.items():
        r5, r10 = runs_for_mde(disc, 0.05, tpr, dens), runs_for_mde(disc, 0.10, tpr, dens)
        cut = runs_saved(fits, dens)["runs_saved_share"]
        lines.append(f"| {name} | {dens:.0%} | {r5:.0f} | {r10:.0f} | {cut:.0%} |")
    text = "\n".join(lines) + "\n"
    if args.out:
        Path(args.out).write_text(text)
    if args.json:
        Path(args.json).write_text(json.dumps({"flags": dict(flags), "mix": mix, "theta": theta,
                                               "disc": disc, "tickets_per_run": tpr}, indent=2))
    print(text)


if __name__ == "__main__":
    main()
