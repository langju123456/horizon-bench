"""Paired comparison for the few-shot drift experiment (eval/drift.py): variation off vs on, same questions.

    python scripts/drift_stats.py reports/prevention/drift.jsonl reports/prevention/drift_stats.json
"""
from __future__ import annotations

import json
import sys
from math import comb
from pathlib import Path

from horizon_bench.evalstats import paired_cluster_diff


def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact p for the discordant pairs b (off wrong, on right) and c (off right, on wrong)."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2**n)


def main(src: Path, out: Path) -> None:
    rows = [json.loads(line) for line in src.read_text().splitlines() if line.strip()]
    by = {(r["order"], r["position"], r["variation"]): r for r in rows}
    keys = sorted({(o, p) for o, p, _ in by if (o, p, False) in by and (o, p, True) in by})
    result: dict = {"pairs": len(keys), "orders": len({o for o, _ in keys})}
    for name, field in (("error", lambda r: r["error"]), ("incorrect", lambda r: not r["correct"]),
                        ("stray_figure", lambda r: bool(r["stray"])),
                        ("wrong_month", lambda r: bool(r["wrong_month"]))):
        for part, lo, hi in (("all", 0, 99), ("positions_1_10", 0, 9), ("positions_11_20", 10, 19)):
            sel = [(o, p) for o, p in keys if lo <= p <= hi]
            off = sum(field(by[(o, p, False)]) for o, p in sel)
            on = sum(field(by[(o, p, True)]) for o, p in sel)
            b = sum((not field(by[(o, p, True)])) and field(by[(o, p, False)]) for o, p in sel)  # fixed by variation
            c = sum(field(by[(o, p, True)]) and (not field(by[(o, p, False)])) for o, p in sel)  # broken by it
            cl_off, cl_on = {}, {}
            for o, p in sel:
                cl_off.setdefault(o, {})[p] = float(field(by[(o, p, False)]))
                cl_on.setdefault(o, {})[p] = float(field(by[(o, p, True)]))
            d = paired_cluster_diff(cl_off, cl_on)
            result[f"{name}/{part}"] = {"n": len(sel), "off": off, "on": on, "fixed_by_variation": b,
                                        "broken_by_variation": c, "mcnemar_exact_p": round(mcnemar_exact(b, c), 4),
                                        "diff_on_minus_off": round(d.diff, 4),
                                        "ci95": [round(d.boot_low, 4), round(d.boot_high, 4)]}
    out.write_text(json.dumps(result, indent=1))
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
