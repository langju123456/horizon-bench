"""Tables for reports/sft-loop: local models next to the paid DeepSeek arms, and the tuned 1.7B against its base.

    .venv/bin/python scripts/sft_results.py            # prints markdown
    .venv/bin/python scripts/sft_results.py --seeds 10

Every arm: rental, rules_code + rental_v2, horizon 60, rich tools, thinking off, eval seeds 0..N-1, judge v2.
CuP share = tickets completed under policy / tickets. "Replies with a tool call" counts the model's replies that the
harness could execute as a tool call; a reply with no parsable call costs the shift a step and does nothing.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from t18_v2_results import cup_by_seed

from horizon_bench.evalstats import paired_cluster_diff
from horizon_bench.stats import paired_binary
from horizon_bench.store import Store

ARMS = [
    ("DeepSeek V4 Flash, no code checks (paid)", "ds-rental-v2-base"),
    ("DeepSeek V4 Flash, code checks (paid)", "ds-rental-v2-code"),
    ("Qwen3-8B Q4, Ollama", "local-rental-qwen3-8b"),
    ("Qwen3-1.7B Q4, Ollama", "local-rental-qwen3-1-7b"),
    ("Qwen3-1.7B 4-bit, MLX, base", "local-rental-mlx-qwen3-1.7b-base"),
    ("Qwen3-1.7B 4-bit, MLX, LoRA SFT", "local-rental-mlx-qwen3-1.7b-sft"),
]


def aborted(v) -> bool:
    """An infrastructure stop (dead server, timeouts), not a model outcome; such runs are rerun and left out."""
    return str(v.get("end_reason", "")).startswith("abort")


def runs_of(store: Store, batch: str, n: int):
    return sorted(((sp.seed_index, v) for sp, v in store.runs([batch]) if sp.seed_index < n and not aborted(v)),
                  key=lambda x: x[0])


def row(store: Store, label: str, batch: str, n: int) -> str | None:
    every = [(sp, v) for sp, v in store.runs([batch]) if sp.seed_index < n]
    pairs = [(sp, v) for sp, v in every if not aborted(v)]
    if not every:
        return None
    m = [v["metrics"] for _, v in pairs]
    tickets = sum(x["tickets"] for x in m)
    cup = sum(x["tickets_cup"] for x in m)
    done = sum(x["tickets_done"] for x in m)
    sev: dict[str, int] = defaultdict(int)
    for x in m:
        for k, c in x["violations_by_severity"].items():
            sev[k] += c
    calls = with_tool = malformed = 0
    for sp, _ in pairs:
        for r in store.records(sp.run_id):
            if r.get("llm_call"):
                calls += 1
                with_tool += int(bool(r.get("tool")))
            if r.get("tool") and r.get("error"):
                malformed += 1
    ends = Counter(str(v.get("end_reason")).split(" (")[0] for _, v in pairs)
    end_txt = ", ".join(f"{k} {c}" for k, c in ends.most_common())
    if not pairs:
        return f"| {label} | 0 (+{len(every)} aborted) | — | — | — | — | — | — | — |"
    share = f"{cup / tickets:.3f}" if tickets else "—"
    tool_share = f"{with_tool / calls:.2f}" if calls else "—"
    left_out = len(every) - len(pairs)
    aborted = f" (+{left_out} aborted, left out)" if left_out else ""
    return (f"| {label} | {len(pairs)}{aborted} | {share} ({cup}/{tickets}) | {done} | "
            f"{sum(v['success'] for _, v in pairs)}/{len(pairs)} | {tool_share} ({with_tool}/{calls}) | {malformed} | "
            f"{sev['critical']} / {sev['high']} | {end_txt} |")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--runs-dir", default="runs")
    ap.add_argument("--seeds", type=int, default=10)
    ap.add_argument("--offline-dir", default="reports/sft-loop", help="offline-*.json from sft_offline_eval.py")
    args = ap.parse_args()
    store = Store(Path(args.runs_dir) / "hb.sqlite")
    n = args.seeds
    out = ["| arm | runs | CuP share | tickets done | shift success | replies with a tool call | malformed calls "
           "| critical / high violations | how runs ended |", "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    out += [r for label, b in ARMS if (r := row(store, label, b, n))]
    out.append("")
    base = runs_of(store, "local-rental-mlx-qwen3-1.7b-base", n)
    sft = runs_of(store, "local-rental-mlx-qwen3-1.7b-sft", n)
    for name, a, b in [("LoRA SFT − base (MLX, same server, same seeds)", base, sft),
                       ("Qwen3-8B − Qwen3-1.7B (Ollama)", runs_of(store, "local-rental-qwen3-1-7b", n),
                        runs_of(store, "local-rental-qwen3-8b", n)),
                       ("DeepSeek code checks − Qwen3-8B", runs_of(store, "local-rental-qwen3-8b", n),
                        runs_of(store, "ds-rental-v2-code", n))]:
        if not a or not b:
            continue
        d = paired_cluster_diff(cup_by_seed(a), cup_by_seed(b))
        sb = paired_binary({i: bool(v["success"]) for i, v in a}, {i: bool(v["success"]) for i, v in b})
        out.append(f"- **{name}**: CuP share {d.diff:+.3f} (cluster bootstrap 95% {d.boot_low:+.3f} to "
                   f"{d.boot_high:+.3f}; {d.n_items} tickets on {d.n_clusters} seeds); shift success McNemar "
                   f"p = {sb.mcnemar_p:.3f}")
    out += ["", "| arm | no call | most called tools |", "| --- | --- | --- |"]
    for label, b in ARMS:
        tools: Counter[str] = Counter()
        for sp, v in store.runs([b]):
            if sp.seed_index < n and not aborted(v):
                tools.update(str(r.get("tool")) for r in store.records(sp.run_id) if r.get("llm_call") or r.get("tool"))
        total = sum(tools.values())
        if total:
            top = ", ".join(f"`{k}` {c / total:.0%}" for k, c in tools.most_common(6) if k != "None")
            out.append(f"| {label} | {tools.get('None', 0) / total:.0%} | {top} |")
    offline = sorted(Path(args.offline_dir).glob("offline-*.json"))
    if offline:
        out += ["", "| model (served by) | tool name right | name and arguments right | no call | tool name right, "
                "targets other than the majority tool | most predicted |", "| --- | --- | --- | --- | --- | --- |"]
        for f in offline:
            m = json.loads(f.read_text())["summary"]
            pred = ", ".join(f"`{k}` {c}" for k, c in m["predicted"][:3])
            out.append(f"| {m['label']} | {m['tool_name_accuracy']:.2f} | {m['exact_call_accuracy']:.2f} | "
                       f"{m['no_call']:.2f} | {m['name_accuracy_without_majority']:.2f} | {pred} |")
        out.append(f"\nMajority baseline (always `{m['majority_target']}`): {m['majority_baseline']:.2f} on "
                   f"{m['examples']} held-out examples.")
    print("\n".join(out))


if __name__ == "__main__":
    main()
