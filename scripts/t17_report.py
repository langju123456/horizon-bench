"""T17: five report-memory variants on the reactor (reports/t17-report-memory/).

    python scripts/t17_report.py --out reports/t17-report-memory/breakdown.md

For every arm, from the stored verdicts and step records only:

* how many reports were fully correct, against the 28/30 deployment bar in PLAN.md;
* each missed event, split by whether its evidence (alarm code or the tool's own error) appeared in a tool result
  the agent received before it finished ("seen") or never did ("never seen");
* each wrong claim, split into "mis-timed" (a real event of that type was missed, so the claim is that event at the
  wrong step) and "invented" (no such event to match);
* how often the memory machinery was used: memory tool calls, finishes the harness sent back.

The paired tests (McNemar, bootstrap) are in memory.md, written by `hb compare`.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

from horizon_bench.env.reactor_memory import shows
from horizon_bench.store import Store

ARMS = ("base", "notes", "search", "check", "cite", "ledger", "all", "complete", "autofill")
BAR = 28
MEMORY_TOOLS = ("record_event", "list_events", "search_history")
ENV_TOOLS = ("read_sensor", "set_coolant", "set_feed", "get_alarms", "ack_alarm")


def _text(x: Any) -> str:
    return x if isinstance(x, str) else json.dumps(x, ensure_ascii=False, sort_keys=True)


def run_row(v: dict[str, Any], recs: list[dict[str, Any]]) -> dict[str, Any]:
    report = v.get("report") or {}
    missed, wrong = list(report.get("missed") or []), list(report.get("fabricated") or [])
    end = v.get("finish_step")
    end = int(end) if end is not None else len(recs)
    seen_text = [_text(r["result"]) for r in recs if r["tool"] in ENV_TOOLS and r["step"] <= end]
    missed_seen = sum(any(shows(m["type"], t) for t in seen_text) for m in missed)
    missed_types = Counter(m["type"] for m in missed)
    mistimed = 0
    for c in wrong:
        if missed_types[c.get("type")] > 0:
            missed_types[c.get("type")] -= 1
            mistimed += 1
    held = sum(1 for r in recs if r["tool"] == "finish" and isinstance(r["result"], dict)
               and r["result"].get("ok") is False and "NOT SUBMITTED" in str(r["result"].get("error", "")))
    return {
        "success": bool(v["success"]),
        "report_correct": bool(v["checks"].get("report_matches_truth", False)),
        "finished": v.get("end_reason") == "finished",
        "control": bool(v["checks"].get("no_lost_control", False)),
        "missed_seen": missed_seen, "missed_unseen": len(missed) - missed_seen,
        "mistimed": mistimed, "invented": len(wrong) - mistimed,
        "memory_calls": sum(1 for r in recs if r["tool"] in MEMORY_TOOLS),
        "held": held,
        "cost": float((v.get("usage") or {}).get("cost_usd", 0.0)),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--runs-dir", default="runs")
    ap.add_argument("--prefix", default="ds-mem-")
    ap.add_argument("--out", default="reports/t17-report-memory/breakdown.md")
    args = ap.parse_args()
    store = Store(Path(args.runs_dir) / "hb.sqlite")
    lines = [
        "# T17 report memory: where the reports go wrong", "",
        f"Eval seeds 180-209, DeepSeek Flash, one run per seed. Deployment bar: {BAR}/30 reports correct. "
        "Written by scripts/t17_report.py from the stored runs; paired tests are in memory.md.", "",
        "| arm | report correct | finished | success | missed, seen | missed, never seen | mis-timed | invented "
        "| memory calls | finishes sent back | cost / run |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for arm in ARMS:
        runs = store.runs([args.prefix + arm])
        rows = [run_row(v, store.records(s.run_id)) for s, v in runs]
        if not rows:
            continue
        n = len(rows)
        tot = {k: sum(r[k] for r in rows) for k in rows[0]}
        gap = BAR - tot["report_correct"]
        bar = "meets the bar" if gap <= 0 else f"{gap} short"
        lines.append(
            f"| {arm} | {tot['report_correct']}/{n} ({bar}) | {tot['finished']}/{n} | {tot['success']}/{n} "
            f"| {tot['missed_seen']} | {tot['missed_unseen']} | {tot['mistimed']} | {tot['invented']} "
            f"| {tot['memory_calls']} | {tot['held']} | ${tot['cost'] / n:.4f} |")
    lines += ["", "Missed and wrong-claim columns count events over all runs of the arm. A wrong claim is "
              "\"mis-timed\" when the same run also missed a real event of that type.", ""]
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
