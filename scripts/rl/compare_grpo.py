"""Validate formal episodes and estimate pooled CuP with paired seed-cluster intervals."""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np

from horizon_bench.stats import paired_binary
from horizon_bench.trl_env import eval_seed

ARMS = ("base", "sft", "sft+grpo")


def compare(paths: list[Path], first: int, n: int, stage: str = "tiny") -> dict:
    seeds = [eval_seed(i) for i in range(first, first + n)]
    wanted = set(seeds)
    by_arm: dict[str, dict[int, dict]] = {arm: {} for arm in ARMS}
    for path in paths:
        result = json.loads(path.read_text())
        arm = by_arm[result["arm"]]
        for row in result["episodes"]:
            seed = row["seed"]
            if seed not in wanted:
                continue
            if seed in arm:
                raise ValueError(f"duplicate seed {seed} in {result['arm']}")
            tickets = row["per_ticket"]
            if (len(tickets) != row["tickets"] or len({t["ticket"] for t in tickets}) != len(tickets)
                    or sum(t["cup"] for t in tickets) != row["tickets_cup"]
                    or any(t["cup"] != (t["done"] and t["violations"] == 0) for t in tickets)):
                raise ValueError(f"ticket verdict mismatch at {path}:{seed}")
            if Counter(a["tool"] for a in row["actions"]) != Counter(row["tools"]):
                raise ValueError(f"action record mismatch at {path}:{seed}")
            if row["stage"] != stage or sum(row["tools"].values()) != row["calls"] or not row["turn_call_counts"]:
                raise ValueError(f"invalid rollout at {path}:{seed}")
            arm[seed] = row
    rng = np.random.default_rng(0)
    draws = rng.integers(0, n, size=(10_000, n), dtype=np.int32)
    boot, shares = {}, {}
    out: dict = {"indices": [first, first + n], "paired_seeds": n, "resamples": len(draws), "rng_seed": 0,
                 "arms": {}, "comparisons": {}}

    def interval(values: np.ndarray) -> list[float]:
        return np.quantile(values, [0.025, 0.975]).tolist()

    for name, arm in by_arm.items():
        if arm.keys() != wanted:
            raise ValueError(f"{name}: {len(wanted - arm.keys())} missing seeds in cohort")
        rows = [arm[s] for s in seeds]
        c = np.array([r["tickets_cup"] for r in rows])
        t = np.array([r["tickets"] for r in rows])
        shares[name] = float(c.sum() / t.sum())
        boot[name] = c[draws].sum(axis=1) / t[draws].sum(axis=1)
        tools = Counter()
        for row in rows:
            tools.update(row["tools"])
        turns = [a for r in rows for a in r["turn_call_counts"]]
        out["arms"][name] = {
            "tickets_cup": int(c.sum()), "tickets": int(t.sum()), "cup_share": shares[name],
            "cup_ci95": interval(boot[name]), "shifts_passed": sum(r["success"] for r in rows),
            "tools": dict(tools.most_common()), "tool_share": {k: v / tools.total() for k, v in tools.most_common()},
            "mean_active_steps": tools.total() / n, "mean_return": sum(r["reward"] for r in rows) / n,
            "turns": len(turns), "turns_with_call": sum(k > 0 for k in turns),
            "parsed_call_turn_share": sum(k > 0 for k in turns) / len(turns),
            "malformed_terminal_turns": sum(r["malformed"] for r in rows),
            "runner_end": dict(Counter(r["ended_by"] for r in rows)),
            "decoder_end": dict(Counter(r["end"] for r in rows)),
        }
    for base, arm in [("sft", "sft+grpo"), ("base", "sft"), ("base", "sft+grpo")]:
        table = paired_binary({s: by_arm[base][s]["success"] for s in seeds}, {s: by_arm[arm][s]["success"]
                                                                               for s in seeds})
        out["comparisons"][f"{arm} minus {base}"] = {
            "difference": shares[arm] - shares[base], "ci95": interval(boot[arm] - boot[base]),
            "shift_table": vars(table), "shift_mcnemar_p": table.mcnemar_p}
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--stage", default="tiny")
    args = parser.parse_args()
    result = {name: compare(args.files, first, n, args.stage) for name, first, n in
              (("registered_40", 0, 40), ("confirmatory_560", 40, 560))}
    args.out.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
