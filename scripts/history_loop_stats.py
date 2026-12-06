"""Read-only statistics over historical runs: how often a run exhausts its step budget, and how often it makes
>= 3 identical consecutive tool calls (the loop-guard threshold). Nothing is re-run.

    python scripts/history_loop_stats.py runs reports/prevention/history_loop_stats.json
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path


def longest_repeat(records: list[dict]) -> tuple[int, str | None]:
    """Longest run of identical (tool, args) among the agent's consecutive tool calls, and its tool."""
    best, best_tool, run, prev = 0, None, 0, None
    for r in records:
        if not r.get("agent_active") or r.get("tool") is None:
            continue
        key = json.dumps([r["tool"], r.get("args")], sort_keys=True)
        run = run + 1 if key == prev else 1
        prev = key
        if run > best:
            best, best_tool = run, r["tool"]
    return best, best_tool


def window_repeat(records: list[dict], window: int = 8, n: int = 4) -> bool:
    keys = [json.dumps([r["tool"], r.get("args")], sort_keys=True) for r in records
            if r.get("agent_active") and r.get("tool") is not None]
    return any(Counter(keys[i:i + window]).most_common(1)[0][1] >= n for i in range(max(1, len(keys) - window + 1))
               if keys[i:i + window])


def main(runs: Path, out: Path) -> None:
    total = Counter()
    groups: dict[str, Counter] = {"llm": Counter(), "scripted": Counter()}
    tools: Counter = Counter()
    ends: dict[str, Counter] = {"llm": Counter(), "scripted": Counter()}
    for d in sorted(runs.iterdir()):
        v, t = d / "verdict.json", d / "trace.jsonl"
        if not (v.exists() and t.exists()):
            total["missing_files"] += 1
            continue
        verdict = json.loads(v.read_text())
        records = [json.loads(line) for line in t.read_text().splitlines() if line.strip()]
        kind = "llm" if any(r.get("llm_call") for r in records) else "scripted"
        g = groups[kind]
        g["runs"] += 1
        end = str(verdict.get("end_reason"))
        ends[kind]["abort:*" if end.startswith("abort:") else end] += 1
        if end == "horizon":
            g["step_budget_exhausted_without_finish"] += 1
        if end.startswith("abort:"):
            g["aborted"] += 1
        longest, tool = longest_repeat(records)
        for k in (3, 5, 10):
            if longest >= k:
                g[f"consecutive_identical_ge{k}"] += 1
                if k == 3:
                    tools[tool] += 1
                    g["ge3_and_success"] += bool(verdict.get("success"))
        g["window_4_of_8"] += window_repeat(records)
        g["loop_events_flagged"] += bool(verdict.get("loop_events"))
        g["success"] += bool(verdict.get("success"))
    result = {"groups": {k: dict(v) for k, v in groups.items()}, "end_reasons": {k: dict(v) for k, v in ends.items()},
              "tools_in_ge3_runs": tools.most_common(12), "skipped": dict(total)}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=1, ensure_ascii=False))
    print(json.dumps(result, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
