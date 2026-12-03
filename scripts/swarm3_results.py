"""Swarm round three (reports/swarm/PLAN-3.md): workers handed the shift's lessons, against round two's cells.

    python scripts/swarm3_results.py --out reports/swarm/results-3.md
"""

from __future__ import annotations

import argparse
import statistics
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from swarm2_results import STEPWISE, by_kind, diff_row, share
from t18_report import arm_rows

from horizon_bench.store import Store

CELLS = {"single_r3": "dsa-rental-r3", "swarm_r3": "dsa-swarm-r3", "swarm_lessons": "dsa-swarm-lessons"}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--runs-dir", default="runs")
    ap.add_argument("--out", default="reports/swarm/results-3.md")
    a = ap.parse_args()
    store = Store(Path(a.runs_dir) / "hb.sqlite")

    def load(batch: str) -> list[tuple[int, dict[str, Any]]]:
        return [(i, v) for i, v in arm_rows(store, batch) if not str(v.get("end_reason") or "").startswith("abort")]

    cells = {k: load(b) for k, b in CELLS.items()}
    lines = ["# Swarm round three: workers handed the shift's lessons", "",
             "Written by scripts/swarm3_results.py. Plan: [PLAN-3.md](PLAN-3.md). Round-three task definition in all "
             "cells; eval seeds 0-29.", "", "| cell | batch | runs | CuP share (mean) | shift success | cost / run |",
             "| --- | --- | --- | --- | --- | --- |"]
    for k, b in CELLS.items():
        rs = cells[k]
        if not rs:
            continue
        swarm = k.startswith("swarm")
        cost = statistics.mean(float(v["metrics"]["swarm"]["cost_usd"]) if swarm
                               else float((v.get("usage") or {}).get("cost_usd", 0.0)) for _, v in rs)
        lines.append(f"| {k} | `{b}` | {len(rs)} | {statistics.mean(share(v) for _, v in rs):.3f} | "
                     f"{sum(bool(v['success']) for _, v in rs)}/{len(rs)} | ${cost:.4f} |")
    lines += ["", "## Paired differences (cluster bootstrap 95%)", "",
              "| comparison | CuP share difference | 95% interval | pairs |", "| --- | --- | --- | --- |"]
    if cells["swarm_r3"] and cells["swarm_lessons"]:
        lines.append(diff_row("lessons − swarm r3", cells["swarm_r3"], cells["swarm_lessons"]))
        lines.append(diff_row("lessons − swarm r3, waiver and cross_org only", cells["swarm_r3"],
                              cells["swarm_lessons"], STEPWISE))
        lines.append(diff_row("lessons − swarm r3, biz_query only", cells["swarm_r3"], cells["swarm_lessons"],
                              ("biz_query",)))
    if cells["single_r3"] and cells["swarm_lessons"]:
        lines.append(diff_row("lessons − single r3", cells["single_r3"], cells["swarm_lessons"]))
    tab = {k: by_kind(rs) for k, rs in cells.items() if rs}
    kinds = sorted({kind for t in tab.values() for kind in t})
    lines += ["", "## CuP by ticket kind (done under policy / tickets)", "",
              "| kind | " + " | ".join(tab) + " |", "| --- |" + " --- |" * len(tab)]
    for kind in kinds:
        lines.append(f"| {kind} | " + " | ".join(f"{t.get(kind, (0, 0))[0]}/{t.get(kind, (0, 0))[1]}"
                                                  for t in tab.values()) + " |")
    Path(a.out).write_text("\n".join(lines) + "\n")
    print(Path(a.out).read_text())


if __name__ == "__main__":
    main()
