"""LLM judge, round two (reports/llm-judge/PLAN-2.md), the parts that need no new model call.

    python scripts/judge_round2.py --out reports/llm-judge/round2-free.md

1. How a jury's votes are combined, on the cached answers of the first round (views v1) and of amendment 2 (views
   v2, entity-sliced, re-asked where the view changed): majority vote; Flash alone; and an asymmetric rule in which
   Flash's verdict stands and a weaker judge can only send a ticket Flash passed to a stronger reviewer (escalate),
   never overturn it.
2. Whether the pre-registered cascade bar could be met at all with the calibration set's size: for n tickets above a
   threshold, the most errors the exact bound allows (Trust or Escalate's fixed-sequence test, alpha 0.1, delta 0.1).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import llm_judge_run as R

from horizon_bench import llmjudge as lj

JURY = ("flash", "qwen", "glm")
WEAK = ("qwen", "glm")


def rows(path: Path) -> list[dict[str, Any]]:
    return [json.loads(x) for x in path.read_text().splitlines() if x.strip()] if path.exists() else []


def answers(paths: list[Path]) -> dict[tuple[str, str], bool | None]:
    out: dict[tuple[str, str], bool | None] = {}
    for p in paths:  # later files win
        for r in rows(p):
            if "error" in r:
                continue
            out[(r["judge"], r["item"])] = lj.parse_judgment(r.get("text", "")).get("success")
    return out


def fmt(x: float) -> str:
    return "-" if x != x else f"{x:.2f}"


def line(name: str, pairs: list[tuple[bool, bool]], total: int, escalated: int = 0) -> str:
    a = lj.agreement(pairs)
    return (f"| {name} | {a['n']}/{total} | {escalated} | {fmt(a['accuracy'])} | {fmt(a['kappa'])} | "
            f"{fmt(a['false_pass'])} | {fmt(a['false_fail'])} |")


def rules_table(items: list[dict[str, Any]], ans: dict[tuple[str, str], bool | None]) -> list[str]:
    test = [i for i in items if i["part"] == "test" and i.get("gt_success") is not None]
    out = []
    for name in ("flash", "majority", "flash, weak FAIL escalates"):
        pairs, esc = [], 0
        for i in test:
            v = {j: ans.get((j, i["key"])) for j in JURY}
            if name == "flash":
                p = v["flash"]
            elif name == "majority":
                p = lj.jury_vote([v[j] for j in JURY])
            else:
                p = v["flash"]
                if p is True and any(v[w] is False for w in WEAK):
                    esc += 1
                    continue
            if p is not None:
                pairs.append((p, bool(i["gt_success"])))
        out.append(line(name, pairs, len(test), esc))
    return out


def feasibility(alpha: float, delta: float) -> list[str]:
    out = ["| tickets above the threshold | most errors allowed | error rate that still certifies |", "|---|---|---|"]
    for n in (50, 100, 174, 207, 300, 400):
        k = -1
        while k + 1 <= n and lj.binom_upper(k + 1, n, delta) <= alpha:
            k += 1
        out.append(f"| {n} | {k if k >= 0 else 'none'} | {fmt(k / n) if k >= 0 else '-'} |")
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default="reports/llm-judge/round2-free.md")
    a = ap.parse_args()
    items, _ = R.load_items()
    v1 = answers([R.WORK / "cache-jury.jsonl", R.WORK / "cache-jury-retry.jsonl"])
    v2 = dict(v1)
    v2.update(answers([R.WORK / "cache-jury-v2.jsonl"]))
    head = ["| rule | decided | escalated | accuracy | kappa | false pass | false fail |",
            "|---|---|---|---|---|---|---|"]
    lines = ["# LLM judge round two: what needs no new model call", "",
             "Written by `scripts/judge_round2.py` from the cached judge answers of round one. Reference: the code "
             "judge's `done` on the 400 test tickets (DeepSeek agents). Views v2 are the entity-sliced views of "
             "amendment 2 (re-asked only where the view changed; exploratory, fixed after reading the "
             "disagreements). Escalated tickets are left out of the agreement columns.", "",
             "## 1. Combining the jury's votes", "", "### Views v1 (as pre-registered)", "", *head,
             *rules_table(items, v1), "", "### Views v2 (entity-sliced)", "", *head, *rules_table(items, v2), "",
             f"## 2. How many errors the cascade's bar allows (alpha {R.ALPHA}, delta {R.DELTA})", "",
             "Fixed-sequence testing certifies a threshold when the exact upper bound on the error rate of the "
             "tickets above it stays at or below alpha. Round one's top confidence bin for Pro had 14 errors in 174.",
             "", *feasibility(R.ALPHA, R.DELTA)]
    Path(a.out).write_text("\n".join(lines) + "\n")
    print(Path(a.out).read_text())


if __name__ == "__main__":
    main()
