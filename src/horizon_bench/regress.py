"""hb regress (T6): a suite of checks against a stored baseline, so a harness change can be judged in one command.

An item is (name, batch, seed indices, outcome, tolerated drop). Its baseline is the per-seed values of that
outcome, stored in ``baseline.json`` by ``--set-baseline``. A later run of the same cell (the batch name may carry
``{tag}``, or ``--use name=batch`` points an item at another batch) is compared seed by seed:

* the paired difference current - baseline gets a 95 % bootstrap interval over seeds;
* **regressed** only when the whole interval lies below ``-threshold`` (for an outcome where lower is better, the
  sign is flipped first): a drop that the interval cannot tell from noise, or one smaller than the tolerated
  drop, passes;
* **better** when the whole interval lies above 0.
Any regressed item makes the command exit 1, so it can gate a merge.
"""

from __future__ import annotations

import json
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from horizon_bench.compare import BINARY, NUMERIC
from horizon_bench.stats import paired_bootstrap
from horizon_bench.store import Store

LOWER_IS_BETTER = {"cost_usd", "late_alarm_share", "tokens", "steps_per_call"}


@dataclass(frozen=True)
class Item:
    name: str
    batch: str
    seeds: tuple[int, int]
    metric: str
    threshold: float
    note: str = ""

    @property
    def sign(self) -> int:
        return -1 if self.metric in LOWER_IS_BETTER else 1


def load_suite(path: Path) -> list[Item]:
    data = tomllib.loads(path.read_text())
    items = []
    for raw in data.get("item", []):
        lo, _, hi = str(raw["seeds"]).partition(":")
        if raw["metric"] not in BINARY and raw["metric"] not in NUMERIC:
            raise SystemExit(f"{raw['name']}: unknown metric {raw['metric']!r}")
        items.append(Item(raw["name"], raw["batch"], (int(lo), int(hi)), raw["metric"], float(raw["threshold"]),
                          raw.get("note", "")))
    return items


def values(store: Store, batch: str, seeds: tuple[int, int], metric: str) -> dict[int, float]:
    fn = BINARY.get(metric) or NUMERIC[metric]
    out = {}
    for spec, verdict in store.runs([batch]):
        if seeds[0] <= spec.seed_index < seeds[1]:
            x = float(fn(verdict, store.records(spec.run_id)))
            if x == x:  # NaN: not measured in this run
                out[spec.seed_index] = x
    return out


def decide(base: dict[int, float], cur: dict[int, float], threshold: float, sign: int = 1,
           resamples: int = 10_000) -> dict[str, Any]:
    keys = sorted(set(base) & set(cur))
    if len(keys) < 2:
        return {"n": len(keys), "status": "no data"}
    b = {k: sign * base[k] for k in keys}
    c = {k: sign * cur[k] for k in keys}
    diff, lo, hi = paired_bootstrap(b, c, resamples)
    status = "regressed" if hi < -threshold else "better" if lo > 0 else "pass"
    return {"n": len(keys), "base": sum(base[k] for k in keys) / len(keys),
            "current": sum(cur[k] for k in keys) / len(keys), "diff": sign * diff,
            "interval": sorted((sign * lo, sign * hi)), "status": status}


def run_suite(store: Store, items: list[Item], baseline_path: Path, tag: str = "",
              use: dict[str, str] | None = None, set_baseline: bool = False,
              resamples: int = 10_000) -> tuple[str, int]:
    use = use or {}
    baseline = json.loads(baseline_path.read_text()) if baseline_path.exists() else {}
    lines = ["| item | batch | seeds | metric | baseline | current | difference [95 % CI] | tolerated drop | "
             "status |", "|---|---|---|---|---|---|---|---|---|"]
    regressed = 0
    for it in items:
        batch = use.get(it.name, it.batch.format(tag=tag))
        cur = values(store, batch, it.seeds, it.metric)
        if set_baseline:
            baseline[it.name] = {"batch": batch, "seeds": list(it.seeds), "metric": it.metric,
                                 "values": {str(k): v for k, v in sorted(cur.items())}}
            lines.append(f"| {it.name} | `{batch}` | {it.seeds[0]}-{it.seeds[1] - 1} | {it.metric} | "
                         f"{_mean(cur)} | | | {it.threshold:g} | baseline set ({len(cur)} seeds) |")
            continue
        if it.name not in baseline:
            lines.append(f"| {it.name} | `{batch}` | | {it.metric} | | | | {it.threshold:g} | no baseline |")
            continue
        base = {int(k): float(v) for k, v in baseline[it.name]["values"].items()}
        d = decide(base, cur, it.threshold, it.sign, resamples)
        if d["status"] == "no data":
            lines.append(f"| {it.name} | `{batch}` | | {it.metric} | | | | {it.threshold:g} | no data |")
            continue
        regressed += d["status"] == "regressed"
        lo, hi = d["interval"]
        lines.append(f"| {it.name} | `{batch}` vs `{baseline[it.name]['batch']}` | {d['n']} paired | {it.metric} | "
                     f"{d['base']:.3g} | {d['current']:.3g} | {d['diff']:+.3g} [{lo:+.3g}, {hi:+.3g}] | "
                     f"{it.threshold:g} | **{d['status']}** |")
    if set_baseline:
        baseline_path.parent.mkdir(parents=True, exist_ok=True)
        baseline_path.write_text(json.dumps(baseline, indent=1, sort_keys=True) + "\n")
    return "\n".join(lines), (1 if regressed else 0)


def _mean(xs: dict[int, float]) -> str:
    return f"{sum(xs.values()) / len(xs):.3g}" if xs else "no runs"

