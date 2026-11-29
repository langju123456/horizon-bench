"""Did any model call hit the server's context limit? Reads every LLM step record in runs/hb.sqlite.

    python scripts/context_check.py --limit 16384                 # all batches
    python scripts/context_check.py --limit 16384 --batch retest-base --batch mac-llm

For each batch: model calls, the largest prompt the server reported (prompt_tokens), how close it came to the
limit, and how the bench's own estimate (characters / 4, the `context_tokens` field) compares with the real count.
A prompt at or above 95% of the limit is flagged: a server that silently drops the start of an over-long prompt
(Ollama's OpenAI-compatible endpoint does) would make those runs measure a truncated conversation.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import statistics
from collections import defaultdict
from pathlib import Path


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--db", default="runs/hb.sqlite")
    p.add_argument("--limit", type=int, required=True, help="the server's context length in tokens")
    p.add_argument("--batch", action="append", help="repeatable; default: every batch with model calls")
    p.add_argument("--out", default=None, help="also write the table as markdown here")
    args = p.parse_args()
    db = sqlite3.connect(Path(args.db))
    batches = dict(db.execute("SELECT run_id, batch FROM runs"))
    calls: dict[str, list[tuple[int, int]]] = defaultdict(list)
    for run_id, record in db.execute("SELECT run_id, record FROM steps"):
        r = json.loads(record)
        if not r.get("llm_call"):
            continue
        batch = batches.get(run_id, "?")
        if args.batch and batch not in args.batch:
            continue
        calls[batch].append((int(r.get("prompt_tokens") or 0), int(r.get("context_tokens") or 0)))
    lines = [f"Context check against a {args.limit}-token server limit (prompt_tokens as the server reported them).",
             "", "| batch | model calls | max prompt_tokens | share of limit | calls at >= 95% of limit | "
             "median real / estimated |", "|---|---|---|---|---|---|"]
    flagged = 0
    for batch in sorted(calls):
        rows = calls[batch]
        real = [pt for pt, _ in rows]
        ratio = [pt / est for pt, est in rows if est > 0 and pt > 0]
        near = sum(1 for pt in real if pt >= 0.95 * args.limit)
        flagged += near
        lines.append(f"| {batch} | {len(rows)} | {max(real)} | {max(real) / args.limit:.0%} | {near} | "
                     f"{statistics.median(ratio):.2f} |" if ratio else f"| {batch} | {len(rows)} | - | - | - | - |")
    lines += ["", f"{flagged} calls at or above 95% of the limit." if flagged else
              "No call came within 5% of the limit."]
    text = "\n".join(lines)
    print(text)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text + "\n")
    return 1 if flagged else 0


if __name__ == "__main__":
    raise SystemExit(main())
