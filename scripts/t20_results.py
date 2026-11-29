"""T20 results (reports/t20-harness/PLAN.md): each harness mechanism against its paid-for base, in both families.

    python scripts/t20_results.py --out reports/t20-harness/results.md
    python scripts/t20_results.py --prefix sf-t20 --rental-base sf-t20-rental-base --reactor-base sf-t20-reactor-base

Stored verdicts only. Rental: CuP share per seed, paired with the base and clustered on the seed (evalstats), plus
shift success. Reactor: report correct, kept control and called finish, paired by seed. Runs that aborted on API
errors are left out of both sides and counted. At n = 10 a difference is a direction with an interval, not a verdict.
Transfer (PLAN): a mechanism's effect counts as transferable only with the same direction in both families.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from t18_report import arm_rows
from t18_v2_results import cup_by_seed

from horizon_bench.evalstats import paired_cluster_diff
from horizon_bench.stats import paired_binary
from horizon_bench.store import Store

Runs = list[tuple[int, dict[str, Any]]]
RENTAL = ("compact", "subagent", "route", "selfcheck", "closecheck")
REACTOR = ("compact", "subagent", "route", "selfcheck", "memcomplete")
MECHANISM = {"compact": "ctx_compact", "subagent": "subagent_item", "route": "route_pro", "selfcheck": "self_check",
             "closecheck": "close_check (code)", "memcomplete": "mem_complete (code)"}


def usable(runs: Runs) -> tuple[Runs, int]:
    ok = [(i, v) for i, v in runs if not str(v.get("end_reason") or "").startswith("abort")]
    return ok, len(runs) - len(ok)


def shared(base: Runs, arm: Runs) -> tuple[Runs, Runs]:
    seeds = {i for i, _ in base} & {i for i, _ in arm}
    return [(i, v) for i, v in base if i in seeds], [(i, v) for i, v in arm if i in seeds]


def cost(runs: Runs) -> float:
    return sum(float((v.get("usage") or {}).get("cost_usd", 0.0)) for _, v in runs) / max(len(runs), 1)


def reactor_flags(v: dict[str, Any]) -> dict[str, bool]:
    checks = v.get("checks") or {}
    return {"report": bool(checks.get("report_matches_truth", False)),
            "control": bool(checks.get("no_lost_control", False)),
            "finished": v.get("end_reason") == "finished"}


def rental_row(name: str, base: Runs, arm: Runs, aborted: int) -> tuple[str, float | None]:
    if not arm:
        return f"| {name} | 0 | {aborted} | | | | |", None
    d = paired_cluster_diff(cup_by_seed(base), cup_by_seed(arm))
    succ = paired_binary({i: bool(v["success"]) for i, v in base}, {i: bool(v["success"]) for i, v in arm})
    row = (f"| {name} | {len(arm)} | {aborted} | {d.diff:+.3f} ({d.boot_low:+.3f} to {d.boot_high:+.3f}) "
           f"| {sum(v['success'] for _, v in base)} -> {sum(v['success'] for _, v in arm)} (p {succ.mcnemar_p:.2f}) "
           f"| ${cost(base):.4f} -> ${cost(arm):.4f} | {d.n_items} tickets / {d.n_clusters} seeds |")
    return row, d.diff


def reactor_row(name: str, base: Runs, arm: Runs, aborted: int) -> tuple[str, float | None]:
    if not arm:
        return f"| {name} | 0 | {aborted} | | | | |", None
    b = {i: reactor_flags(v) for i, v in base}
    a = {i: reactor_flags(v) for i, v in arm}
    cells = []
    for key in ("report", "control", "finished"):
        p = paired_binary({i: f[key] for i, f in b.items()}, {i: f[key] for i, f in a.items()})
        cells.append(f"{sum(f[key] for f in b.values())} -> {sum(f[key] for f in a.values())} "
                     f"(p {p.mcnemar_p:.2f})")
    n = len(a)
    diff = (sum(f["report"] + f["control"] for f in a.values()) - sum(f["report"] + f["control"] for f in b.values()))
    row = f"| {name} | {n} | {aborted} | {' | '.join(cells)} | ${cost(base):.4f} -> ${cost(arm):.4f} |"
    return row, diff / max(2 * n, 1)


def sign(x: float | None) -> str:
    if x is None:
        return "not run"
    return "up" if x > 0 else "down" if x < 0 else "flat"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--runs-dir", default="runs")
    ap.add_argument("--prefix", default="ds-t20")
    ap.add_argument("--rental-base", default="ds-rental-v2-code")
    ap.add_argument("--reactor-base", default="ds-flash-h120")
    ap.add_argument("--seeds", type=int, default=10, help="base seeds used for the pairing (0 .. seeds-1)")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    store = Store(Path(args.runs_dir) / "hb.sqlite")

    def load(batch: str) -> tuple[Runs, int]:
        return usable([(i, v) for i, v in arm_rows(store, batch) if i < args.seeds])

    lines = [f"# T20 results: harness mechanisms against their base ({args.prefix})", "",
             "Written by scripts/t20_results.py from the stored runs. Plan: PLAN.md. Pairs are by seed; aborted runs "
             "are left out of both sides. At this n a difference is a direction with an interval, not a verdict.", ""]
    effects: dict[str, dict[str, float | None]] = {}

    rbase, rab = load(args.rental_base)
    lines += [f"## Rental (base `{args.rental_base}`, {len(rbase)} usable runs, {rab} aborted)", "",
              "| arm | runs | aborted | CuP share difference (cluster bootstrap 95%) | shift success | cost / run "
              "| pairs |", "| --- | --- | --- | --- | --- | --- | --- |"]
    for m in RENTAL:
        arm, ab = load(f"{args.prefix}-rental-{m}")
        b, a = shared(rbase, arm)
        row, eff = rental_row(f"{MECHANISM[m]}", b, a, ab)
        lines.append(row)
        effects.setdefault(m, {})["rental"] = eff

    xbase, xab = load(args.reactor_base)
    lines += ["", f"## Reactor (base `{args.reactor_base}`, {len(xbase)} usable runs, {xab} aborted)", "",
              "| arm | runs | aborted | report correct | kept control | called finish | cost / run |",
              "| --- | --- | --- | --- | --- | --- | --- |"]
    for m in REACTOR:
        arm, ab = load(f"{args.prefix}-reactor-{m}")
        b, a = shared(xbase, arm)
        row, eff = reactor_row(f"{MECHANISM[m]}", b, a, ab)
        lines.append(row)
        effects.setdefault("closecheck" if m == "memcomplete" else m, {})["reactor"] = eff

    lines += ["", "## Transfer (same direction in both families?)", "",
              "Rental direction: CuP share difference. Reactor direction: change in (report correct + kept control).",
              "", "| mechanism | rental | reactor | transfers? |", "| --- | --- | --- | --- |"]
    for m, e in effects.items():
        r, x = sign(e.get("rental")), sign(e.get("reactor"))
        verdict = "yes" if r == x and r in ("up", "down") else "no" if "not run" not in (r, x) else "incomplete"
        name = "code completeness check" if m == "closecheck" else MECHANISM[m]
        lines.append(f"| {name} | {r} | {x} | {verdict} |")
    text = "\n".join(lines) + "\n"
    if args.out:
        Path(args.out).write_text(text)
    print(text)


if __name__ == "__main__":
    main()
