"""Recompute the eight rollout batches from the final Kaggle smoke output."""
import csv
import json
import re
from collections import Counter
from pathlib import Path
from statistics import mean

import matplotlib.pyplot as plt
import numpy as np

OUT = Path(__file__).resolve().parents[2] / "reports/grpo"
RAW = OUT / "raw/smoke"


def main():
    rows = [json.loads(line) for line in (RAW / "smoke_grpo_episodes.jsonl").read_text().splitlines()]
    log = (RAW / "grpo.log").read_text()
    completed = max(map(int, re.findall(r"(\d+)/10\s*\[", log)))
    assert len(rows) % 16 == 0
    batches, counts = [], []
    for i in range(0, len(rows), 16):
        batch = rows[i:i + 16]
        groups = [batch[:8], batch[8:]]
        assert all(len({r["seed"] for r in g}) == 1 for g in groups)
        calls = Counter()
        for r in batch:
            assert sum(r["tools"].values()) == r["calls"]
            calls.update(r["tools"])
        counts.append(calls)
        num = sum(r["tickets_cup"] for r in batch)
        den = sum(r["tickets"] for r in batch)
        batches.append(dict(batch=i // 16 + 1, update_confirmed=i // 16 < completed, episodes=len(batch),
                            mean_reward=mean(r["reward"] for r in batch), tickets_cup=num, tickets=den,
                            cup_share=num / den, positive_episodes=sum(r["tickets_cup"] > 0 for r in batch),
                            flat_groups=sum(len({r["reward"] for r in g}) == 1 for g in groups),
                            calls=calls.total(), list_tickets=calls["list_tickets"]))
    with (OUT / "smoke_batches.csv").open("w") as f:
        writer = csv.DictWriter(f, fieldnames=batches[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(batches)
    with (OUT / "smoke_tools.csv").open("w") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["batch", "tool", "calls", "share"])
        for r, calls in zip(batches, counts, strict=True):
            for tool, count in sorted(calls.items()):
                w.writerow([r["batch"], tool, count, count / calls.total()])
    x = np.arange(1, len(batches) + 1)
    fig, axs = plt.subplots(3, 1, figsize=(8, 7.8), sharex=True, gridspec_kw={"height_ratios": [1, 1, 1.55]})
    for ax, field, label, color in zip(axs[:2], ("mean_reward", "cup_share"), ("Mean return", "CuP (% of tickets)"),
                                       ("#156274", "#95513b"), strict=True):
        ax.plot(x, [r[field] * (100 if field == "cup_share" else 1) for r in batches], "o-", color=color)
        ax.set_ylabel(label)
        ax.set_ylim(bottom=0)
    top = [k for k, _ in sum(counts, Counter()).most_common(5)]
    bottom = np.zeros(len(x))
    for tool, color in zip([*top, "other"], ["#125971", "#629dba", "#92c5be", "#e4bb72", "#cb856c", "#dadad5"],
                           strict=True):
        share = np.array([(c[tool] if tool != "other" else c.total() - sum(c[k] for k in top)) / c.total() * 100
                          for c in counts])
        axs[2].bar(x, share, bottom=bottom, color=color, label=tool)
        bottom += share
    axs[2].set_ylabel("Share of calls (%)")
    axs[2].set_xlabel("Rollout batch (16 episodes, two seeds × eight samples)")
    axs[2].set_xticks(x)
    axs[2].legend(ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.28), frameon=False)
    for ax in axs:
        ax.axvline(completed + 0.5, color="#555555", linestyle=":", lw=1)
        ax.spines[["top", "right"]].set_visible(False)
    fig.suptitle("Smoke run · 7 confirmed updates, 8 observed rollout batches", x=0.54)
    fig.tight_layout()
    fig.savefig(OUT / "smoke.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    main()
