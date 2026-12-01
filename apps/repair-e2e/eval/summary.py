"""Side-by-side summary of τ run files (e.g. before and after a change): pass^k with 95% intervals over tasks, and
the conversation failures eval/analyze.py counts, over the main tasks.

    python -m eval.summary eval/results/tau-ds.jsonl.gz eval/results/tau-conversation-ds.jsonl.gz

Duplicate orders are counted at catalog cost; an order the tenant confirmed as a different problem is not a
duplicate in the system's rule, but the τ goal states have one order per issue, so it still fails the grade.
"""

from __future__ import annotations

import gzip
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

from eval.analyze import trial_facts
from eval.grade import pass_hat_k_ci
from eval.tasks import CATALOG
from horizon_bench.stats import wilson


def load(path: str) -> list[dict[str, Any]]:
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "rt") as fh:
        rows = [json.loads(line) for line in fh if line.strip()]
    last: dict[tuple, dict[str, Any]] = {}
    for r in rows:  # a rerun of an errored trial replaces it
        last[(r["task_id"], r["trial"])] = r
    return list(last.values())


def summarize(path: str) -> dict[str, Any]:
    rows = load(path)
    errors = [r for r in rows if r.get("reward") is None]
    graded = [r for r in rows if r.get("reward") is not None]
    main = [r for r in graded if not r.get("probe")]
    succ: dict[str, list[bool]] = defaultdict(list)
    for r in sorted(main, key=lambda r: (r["task_id"], r["trial"])):
        succ[r["task_id"]].append(r["reward"] == 1.0)
    ci = pass_hat_k_ci(succ)
    facts = [trial_facts(r) for r in main]
    dup_orders = [d for f in facts for d in f["duplicate"]]
    n = len(main)

    def share(k: int) -> str:
        lo, hi = wilson(k, n)
        return f"{k}/{n} ({lo:.2f}–{hi:.2f})"

    kmax = max(ci)
    return {
        "file": Path(path).name, "trials": n, "errors": len(errors),
        "pass^1": "{:.3f} ({:.3f}–{:.3f})".format(*ci[1]),
        f"pass^{kmax}": "{:.3f} ({:.3f}–{:.3f})".format(*ci[kmax]),
        "trials passed": share(sum(r["reward"] == 1.0 for r in main)),
        "trials with a duplicate order": share(sum(bool(f["duplicate"]) for f in facts)),
        "duplicate orders": len(dup_orders),
        "duplicate cost (CNY, catalog)": sum(CATALOG[c][0] for _, c, _ in dup_orders if c in CATALOG),
        "trials with a reply denying an existing order": share(sum(bool(f["false_denial"]) for f in facts)),
        "trials where the manager was asked again": share(sum(f["approval_repeats"] > 0 for f in facts)),
        "trials with an order off the catalog priority": share(sum(bool(f["priority_changed"]) for f in facts)),
        "first order right": share(sum(f["first_order_ok"] is True for f in facts)),
        "agent USD": round(sum(r.get("usd_agent", 0) for r in graded), 3),
        "user USD": round(sum(r.get("usd_user", 0) for r in graded), 3),
    }


def main() -> None:
    cols = [summarize(p) for p in sys.argv[1:]]
    keys = list(cols[0])
    print("| | " + " | ".join(str(c["file"]) for c in cols) + " |")
    print("| --- |" + " --- |" * len(cols))
    for k in keys[1:]:
        print(f"| {k} | " + " | ".join(str(c.get(k, "")) for c in cols) + " |")


if __name__ == "__main__":
    main()
