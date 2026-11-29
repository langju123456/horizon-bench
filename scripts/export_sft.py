"""Export SFT data from scripted experts (horizon_bench.sft_export) on public dev seeds.

    python scripts/export_sft.py --out /tmp/sft --clean 120 --recovery 12 --no-think
    python scripts/export_sft.py --out /tmp/sft --format mlx-turns --turns-per-conv 4

Writes:
* conversations.jsonl: one multi-turn conversation per line, {"messages", "tools"}, mistake turns with weight 0
  (OpenAI chat fine-tuning format);
* with --format mlx-turns, train.jsonl / valid.jsonl: one example per sampled assistant turn, the conversation up to
  and including that turn, for MLX-LM's chat format with --mask-prompt (only the last assistant turn is learned), and
  never a weight-0 turn as the target;
* manifest.json: seeds, counts, what was injected, which demonstrations were dropped because the judge failed them.

Data stays out of the repository (it is regenerated from the code in seconds); only the manifest is reported.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
from pathlib import Path
from typing import Any

from horizon_bench.sft_export import MISTAKES, export_run


def turn_examples(conv: dict[str, Any], k: int, rng: random.Random) -> list[dict[str, Any]]:
    """Up to k examples per conversation: every assistant turn right after a mistake's refusal, then random ones."""
    msgs = conv["messages"]
    turns = [i for i, m in enumerate(msgs) if m["role"] == "assistant" and m.get("weight", 1) != 0]
    after_mistake = [i for i in turns if any(msgs[j].get("weight") == 0 for j in range(max(0, i - 3), i))]
    rest = [i for i in turns if i not in after_mistake]
    pick = after_mistake + rng.sample(rest, min(len(rest), max(0, k - len(after_mistake))))
    clean = [{key: v for key, v in m.items() if key != "weight"} for m in msgs]
    return [{"messages": clean[: i + 1], "tools": conv["tools"]} for i in sorted(pick)]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", required=True)
    ap.add_argument("--family", default="rental", choices=["rental", "reactor"])
    ap.add_argument("--first-seed", type=int, default=100, help="dev seeds start here (0-99 stay for dev checks)")
    ap.add_argument("--clean", type=int, default=100, help="expert shifts with no mistake")
    ap.add_argument("--recovery", type=int, default=10, help="seeds tried per mistake kind (rental only)")
    ap.add_argument("--after-step", type=int, default=3)
    ap.add_argument("--no-think", action="store_true", help="match a Qwen3 /no_think run's system prompt")
    ap.add_argument("--variants", default="rules_code,rental_v2")
    ap.add_argument("--format", choices=["conversations", "mlx-turns"], default="conversations")
    ap.add_argument("--turns-per-conv", type=int, default=4)
    ap.add_argument("--valid-share", type=float, default=0.1)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    llm = {"no_think": True} if args.no_think else None
    variants = tuple(v for v in args.variants.split(",") if v)
    runs: list[dict[str, Any]] = []
    dropped: list[dict[str, Any]] = []
    seed = args.first_seed
    for _ in range(args.clean):
        r = export_run(args.family, seed, variants=variants, llm=llm)
        (runs if r["success"] and not r["mismatches"] else dropped).append(r)
        seed += 1
    if args.family == "rental":
        for kind in MISTAKES:
            for _ in range(args.recovery):
                r = export_run(args.family, seed, variants=variants, mistake=kind, after_step=args.after_step, llm=llm)
                seed += 1
                if not r["injected"]:
                    continue
                (runs if r["success"] and not r["mismatches"] else dropped).append(r)
    convs = [c for r in runs for c in r["conversations"]]
    with (out / "conversations.jsonl").open("w") as f:
        for c in convs:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    files: dict[str, int] = {"conversations.jsonl": len(convs)}
    if args.format == "mlx-turns":
        rng = random.Random(0)
        examples = [e for c in convs for e in turn_examples(c, args.turns_per_conv, rng)]
        rng.shuffle(examples)
        n_valid = max(1, int(len(examples) * args.valid_share))
        for name, rows in (("valid.jsonl", examples[:n_valid]), ("train.jsonl", examples[n_valid:])):
            with (out / name).open("w") as f:
                for e in rows:
                    f.write(json.dumps(e, ensure_ascii=False) + "\n")
            files[name] = len(rows)
    manifest: dict[str, Any] = {
        "family": args.family, "split": "dev", "seeds": [r["seed"] for r in runs], "variants": list(variants),
        "no_think": args.no_think, "kept_runs": len(runs), "dropped_runs": [
            {"seed": r["seed"], "mistake": r["mistake"], "failed": r["failed"], "mismatches": r["mismatches"]}
            for r in dropped],
        "recovery_by_kind": {k: sum(1 for r in runs if r["mistake"] == k) for k in MISTAKES},
        "files": files,
        "sha256": {name: hashlib.sha256((out / name).read_bytes()).hexdigest() for name in files},
    }
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2))
    print(json.dumps({k: manifest[k] for k in ("kept_runs", "recovery_by_kind", "files")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
