"""Multi-model calibration (reports/multi-model/PLAN.md): how well the rental benchmark separates models, and which
tickets carry the separation. Stored verdicts only (judge v2: every batch here runs with rental_v2).

    python scripts/multi_model_report.py --out reports/multi-model/results.md

Per model (batch): CuP share of tickets with a seed-clustered 95% interval, shift success, tokens per run. Per ticket
(seed, ticket id) seen by at least three models: share of models that complete it under policy; a ticket every model
passes or every model fails cannot separate models. Seeds shared by all models give a paired ranking.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from t18_report import arm_rows

from horizon_bench.evalstats import cluster_mean
from horizon_bench.store import Store


def tokens(store: Store, batch: str) -> float:
    rows = store.db.execute(
        "SELECT s.record FROM steps s JOIN runs r ON r.run_id = s.run_id WHERE r.batch = ?", (batch,))
    total = 0
    for (rec,) in rows:
        d = json.loads(rec)
        total += int(d.get("prompt_tokens") or 0) + int(d.get("completion_tokens") or 0)
    n = store.db.execute("SELECT COUNT(*) FROM runs WHERE batch = ?", (batch,)).fetchone()[0]
    return total / max(1, n)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--runs-dir", default="runs")
    ap.add_argument("--anchor", action="append", default=["ds-rental-v2-code"])
    ap.add_argument("--prefix", action="append", default=["bl-rental-", "sf-t20-rental-base"])
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    store = Store(Path(args.runs_dir) / "hb.sqlite")
    batches = list(args.anchor)
    for p in args.prefix:
        like = p.replace("_", "\\_") + "%"
        batches += [b for (b,) in store.db.execute(
            "SELECT DISTINCT batch FROM runs WHERE status = 'done' AND batch LIKE ? ESCAPE '\\' ORDER BY batch",
            (like,))]
    rows: list[tuple[str, Any, int, int, int, float]] = []
    per_ticket: dict[tuple[int, str], dict[str, bool]] = defaultdict(dict)
    usable = []
    for b in dict.fromkeys(batches):
        runs = arm_rows(store, b)
        ok = [(i, v) for i, v in runs if not str(v.get("end_reason", "")).startswith("abort:llm_errors")]
        if not ok:
            continue
        usable.append(b)
        cm = cluster_mean({i: [float(r["cup"]) for r in v["metrics"]["per_ticket"]] for i, v in ok})
        rows.append((b, cm, len(ok), len(runs) - len(ok), sum(int(v["success"]) for _, v in ok), tokens(store, b)))
        for i, v in ok:
            for r in v["metrics"]["per_ticket"]:
                per_ticket[(i, r["ticket"])][b] = bool(r["cup"])
    rows.sort(key=lambda r: -r[1].mean)
    lines = ["# Multi-model calibration on the rental benchmark", "",
             "Written by scripts/multi_model_report.py from the stored runs (judge v2). Plan: PLAN.md. Runs that "
             "aborted on API errors are left out and counted.", "",
             "| model batch | runs | aborted | CuP share (95% CI, seed-clustered) | shift success | tokens per run |",
             "| --- | --- | --- | --- | --- | --- |"]
    for b, cm, n, bad, succ, tok in rows:
        lo, hi = cm.ci() if n > 1 else (float("nan"), float("nan"))
        lines.append(f"| {b} | {n} | {bad} | {cm.mean:.2f} ({lo:.2f} to {hi:.2f}) | {succ}/{n} | {tok:,.0f} |")
    seen = {k: v for k, v in per_ticket.items() if len(v) >= 3}
    always = sum(1 for v in seen.values() if all(v.values()))
    never = sum(1 for v in seen.values() if not any(v.values()))
    lines += ["", f"Tickets seen by at least three models: {len(seen)}; passed by every model {always}, "
              f"by none {never}, "
              f"informative (split the models) {len(seen) - always - never}.", ""]
    if usable:
        lines += ["## Informative tickets (seen by at least three models, split them)", "",
                  "| seed | ticket | models passing | models seeing |", "| --- | --- | --- | --- |"]
        for (i, t), v in sorted(seen.items()):
            k = sum(v.values())
            if 0 < k < len(v):
                lines.append(f"| {i} | {t} | {k} | {len(v)} |")
    text = "\n".join(lines)
    if args.out:
        Path(args.out).write_text(text)
    print(text)


if __name__ == "__main__":
    main()
