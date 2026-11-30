"""Next-action accuracy on the held-out SFT examples (reports/sft-loop/README.md).

Each valid example is the context an agent saw at one step of an expert shift; the target is the expert's call.
The model under test gets the same messages and tools, temperature 0, and its first tool call is compared with the
target: same tool name, and same tool name and arguments. Cheaper than whole shifts, and not stuck at the floor.

    .venv/bin/python scripts/sft_offline_eval.py --data ~/.horizon-bench/sft/data8k/valid.jsonl \
        --base-url http://127.0.0.1:8092/v1 --label tuned --out reports/sft-loop/offline-tuned.json
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

import httpx


def first_call(msg: dict) -> tuple[str | None, dict | None]:
    calls = msg.get("tool_calls") or []
    if not calls:
        return None, None
    fn = calls[0].get("function") or {}
    raw = fn.get("arguments")
    try:
        args = json.loads(raw) if isinstance(raw, str) else raw
    except json.JSONDecodeError:
        args = None
    return fn.get("name"), args if isinstance(args, dict) else None


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data", required=True)
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--model", default="default_model")
    ap.add_argument("--label", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    rows = [json.loads(x) for x in Path(args.data).read_text().splitlines()]
    client = httpx.Client(base_url=args.base_url, timeout=300)
    results = []
    for r in rows:
        target_name, target_args = first_call(r["messages"][-1])
        payload = {"model": args.model, "messages": r["messages"][:-1], "tools": r["tools"], "temperature": 0,
                   "max_tokens": 400}
        try:
            msg = client.post("/chat/completions", json=payload).json()["choices"][0]["message"]
            name, got_args = first_call(msg)
        except Exception as e:  # a dropped request counts as no call, and is counted separately
            name, got_args = None, {"error": type(e).__name__}
        results.append({"target": target_name, "got": name, "name_ok": name == target_name,
                        "exact": name == target_name and got_args == target_args})
    n = len(results)
    targets = Counter(x["target"] for x in results)
    summary = {
        "label": args.label, "examples": n,
        "tool_name_accuracy": sum(x["name_ok"] for x in results) / n,
        "exact_call_accuracy": sum(x["exact"] for x in results) / n,
        "no_call": sum(x["got"] is None for x in results) / n,
        "majority_baseline": targets.most_common(1)[0][1] / n, "majority_target": targets.most_common(1)[0][0],
        "predicted": Counter(str(x["got"]) for x in results).most_common(6),
        "name_accuracy_without_majority": (
            sum(x["name_ok"] for x in results if x["target"] != targets.most_common(1)[0][0])
            / max(1, sum(1 for x in results if x["target"] != targets.most_common(1)[0][0]))),
    }
    Path(args.out).write_text(json.dumps({"summary": summary, "items": results}, indent=1))
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
