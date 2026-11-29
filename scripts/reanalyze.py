"""Re-examine the published comparisons with clustered error bars, power and repeat reliability (no model calls).

    python scripts/reanalyze.py --out reports/eval-stats/reanalysis.md

Following Evan Miller, "Adding Error Bars to Evals" (arXiv 2411.00640):

* rental (T18): the per-ticket comparisons were judged with an exact McNemar test that treats every ticket as
  independent. Tickets of one shift share a seed and a trajectory, so here they are clustered on the run (seed):
  paired differences of done-under-policy (CuP) inside each seed, CR1 standard error, t interval on G - 1 degrees
  of freedom and a cluster bootstrap. Grades are judge v2, rebuilt exactly as scripts/t18_rescore.py does; the old
  judge-v1 test is shown beside it.
* reactor (T16, T17): one pass/fail outcome per run, already paired by seed. Shown: the old McNemar test, the
  paired difference with a seed-bootstrap interval, and the smallest difference that design could detect.
* reliability: the three repeats of the rental code and guided arms (agreement per ticket, run-level ICC, whether
  the ranking of the two arms is the same in every repeat), item difficulty and how many tickets every run passes or
  fails (they cannot separate arms).
* cost and quality: which rental arms are dominated on (cost per run, CuP share) (Kapoor et al., "AI Agents That
  Matter"; HAL).
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from t18_rescore import rescore_run

from horizon_bench.compare import BINARY, load
from horizon_bench.evalstats import (
    cluster_mean,
    fleiss_kappa,
    icc,
    kappa,
    mde_mcnemar,
    mde_paired,
    paired_cluster_diff,
    pareto,
)
from horizon_bench.stats import paired_binary
from horizon_bench.store import Store

PREFIX = "ds-rental-"
RENTAL = ["base", "prompt", "code", "approval", "all", "guided", "code-r2", "code-r3", "guided-r2", "guided-r3"]
RENTAL_PAIRS = [("base", "prompt"), ("base", "code"), ("base", "approval"), ("base", "all"), ("code", "guided")]
REACTOR_PAIRS = [
    ("T16", "ds-flash-full-180", "ds-flash-code-180"),
    ("T16", "ds-flash-code-180", "ds-flash-code-preempt-180"),
    ("T16", "ds-flash-code-preempt-180", "ds-flash-code-preempt-schema-180"),
    ("T16", "ds-flash-full-180", "ds-flash-code-preempt-schema-180"),
    ("T17", "ds-mem-base", "ds-mem-complete"),
    ("T17", "ds-mem-base", "ds-mem-autofill"),
    ("T17", "ds-mem3-base", "ds-mem3-complete"),
    ("T17", "ds-mem3-pro-base", "ds-mem3-pro-complete"),
    ("T17", "ds-mem3-pro-complete", "ds-mem3-pro-complete-one"),
]
OUTCOMES = ("success", "finished", "report_correct", "control_kept")
Tickets = dict[int, dict[tuple[str, str], float]]  # seed index -> (ticket, kind) -> CuP 0/1


def rental(store: Store) -> tuple[dict[str, Tickets], dict[str, Tickets], dict[str, dict[int, dict[str, Any]]]]:
    old: dict[str, Tickets] = {}
    new: dict[str, Tickets] = {}
    verdicts: dict[str, dict[int, dict[str, Any]]] = {}
    for arm in RENTAL:
        batch = PREFIX + arm
        code = arm.split("-")[0] in ("code", "guided", "all")
        old[arm], new[arm], verdicts[arm] = {}, {}, {}
        for spec, v in store.runs([batch]):
            rescored = rescore_run(store, spec.run_id, v, code, [], Counter())
            i = spec.seed_index
            old[arm][i] = {(r["ticket"], r["kind"]): float(r["cup"]) for r in v["metrics"]["per_ticket"]}
            new[arm][i] = {(r["ticket"], r["kind"]): float(r["cup"]) for r in rescored["metrics"]["per_ticket"]}
            verdicts[arm][i] = rescored
    return old, new, verdicts


def flat(t: Tickets) -> dict[tuple[int, str, str], bool]:
    return {(i, k[0], k[1]): bool(x) for i, row in t.items() for k, x in row.items()}


def phi(base: Tickets, arm: Tickets) -> float:
    """Correlation of one ticket's outcome across the two arms (the pairing gain in the power formula)."""
    a, b = flat(base), flat(arm)
    keys = sorted(set(a) & set(b))
    if len(keys) < 3:
        return 0.0
    x = np.array([a[k] for k in keys], dtype=float)
    y = np.array([b[k] for k in keys], dtype=float)
    if x.std() == 0 or y.std() == 0:
        return 0.0
    return float(np.corrcoef(x, y)[0, 1])


def fmt(x: float, d: int = 3) -> str:
    return "n/a" if x != x else f"{x:+.{d}f}" if d else f"{x:+.0f}"


def rental_section(old: dict[str, Tickets], new: dict[str, Tickets],
                   verdicts: dict[str, dict[int, dict[str, Any]]]) -> list[str]:
    lines = ["## Rental (T18): tickets clustered on the shift, judge v2", "",
             "Per arm, the CuP share over all tickets with the naive and the clustered standard error. The design "
             "effect is the clustered variance over the naive one: how many times wider the variance is once tickets "
             "of one shift are not treated as independent. Code arms (code, guided, all) keep their judge-v1 "
             "refusals, so their v2 share is a lower bound (PLAN-3).", "",
             "| arm | runs | tickets | CuP share | naive SE | clustered SE | design effect | ICC |",
             "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for arm in RENTAL:
        cl = {i: list(row.values()) for i, row in new[arm].items()}
        cm = cluster_mean(cl)
        lines.append(f"| {arm} | {cm.n_clusters} | {cm.n_items} | {cm.mean:.3f} | {cm.se_naive:.4f} | "
                     f"{cm.se_cluster:.4f} | {cm.design_effect:.2f} | {icc(cl):.3f} |")
    lines += ["", "### Paired comparisons", "",
              "Old: per-ticket exact McNemar as published (judge v1, tickets independent). New: judge v2, paired "
              "difference of CuP inside each seed, clustered on the seed (CR1), t interval on G - 1 degrees of freedom "
              "and a cluster bootstrap. MDE: smallest true difference this design detects with 80% power at alpha "
              "0.05, from the base share, the ICC and the correlation of a ticket's outcome across the two arms.", "",
              "| arm vs base | old (v1, tickets independent) | v2 difference | 95% CI (clustered t) | 95% CI (cluster "
              "bootstrap) | p (clustered) | design effect | MDE | holds? |",
              "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for base, arm in RENTAL_PAIRS:
        a, b = flat(old[base]), flat(old[arm])
        keys = sorted(set(a) & set(b))
        r = paired_binary({j: a[k] for j, k in enumerate(keys)}, {j: b[k] for j, k in enumerate(keys)})
        d = paired_cluster_diff(new[base], new[arm])
        lo, hi = d.ci()
        deff = (d.se_cluster / d.se_naive) ** 2 if d.se_naive > 0 else float("nan")
        cl = {i: list(row.values()) for i, row in new[base].items()}
        p0 = cluster_mean(cl).mean
        m = d.n_items / max(d.n_clusters, 1)
        mde = mde_paired(d.n_clusters, m, p0, icc(cl), phi(new[base], new[arm]))
        sig = lo > 0 or hi < 0
        verdict = ("holds" if sig and r.mcnemar_p < 0.05 else "new effect" if sig else
                   "does not hold" if r.mcnemar_p < 0.05 else "no effect either way")
        lines.append(f"| {arm} vs {base} | fixed {r.arm_only}, broken {r.base_only}, p = {r.mcnemar_p:.3f} | "
                     f"{fmt(d.diff)} | [{fmt(lo)}, {fmt(hi)}] | [{fmt(d.boot_low)}, {fmt(d.boot_high)}] | "
                     f"{d.p_cluster:.3f} | {deff:.2f} | {mde:.3f} | {verdict} |")
    lines += ["", "Shift success (one outcome per run, v2), exact McNemar:", ""]
    for base, arm in RENTAL_PAIRS:
        vb, va = verdicts[base], verdicts[arm]
        r = paired_binary({i: bool(v["success"]) for i, v in vb.items()},
                          {i: bool(v["success"]) for i, v in va.items()})
        lines.append(f"- {arm} vs {base}: {r.both + r.base_only}/{r.n} -> {r.both + r.arm_only}/{r.n}, fixed "
                     f"{r.arm_only}, broken {r.base_only}, p = {r.mcnemar_p:.3f}; MDE at this n with the observed "
                     f"discordance {mde_mcnemar(r.n, (r.arm_only + r.base_only) / max(r.n, 1)):.2f}")
    return lines


def reliability_section(new: dict[str, Tickets], verdicts: dict[str, dict[int, dict[str, Any]]]) -> list[str]:
    lines = ["", "## Test-retest: the same arm three times on the same seeds (judge v2)", "",
             "| arm | tickets seen in all three | all three agree | Fleiss kappa | pairwise Cohen kappa "
             "| run-level ICC of CuP share |", "| --- | --- | --- | --- | --- | --- |"]
    for arm in ("code", "guided"):
        reps = [new[arm], new[f"{arm}-r2"], new[f"{arm}-r3"]]
        f = [flat(r) for r in reps]
        keys = sorted(set(f[0]) & set(f[1]) & set(f[2]))
        ratings = [[f[j][k] for j in range(3)] for k in keys]
        agree = sum(1 for r in ratings if len(set(r)) == 1)
        pair = [kappa([f[x][k] for k in keys], [f[y][k] for k in keys]) for x, y in ((0, 1), (0, 2), (1, 2))]
        seeds = sorted(set(reps[0]) & set(reps[1]) & set(reps[2]))
        shares = {i: [float(np.mean(list(r[i].values()))) for r in reps] for i in seeds}
        lines.append(f"| {arm} | {len(keys)} | {agree} ({agree / max(len(keys), 1):.0%}) | "
                     f"{fleiss_kappa(ratings):.2f} | {', '.join(f'{p:.2f}' for p in pair)} | {icc(shares):.2f} |")
    lines += ["", "Ranking of the two arms in each repeat (pooled CuP share, v2; paired clustered difference "
              "guided - code):", ""]
    for suffix in ("", "-r2", "-r3"):
        c, g = new["code" + suffix], new["guided" + suffix]
        d = paired_cluster_diff(c, g)
        lo, hi = d.ci()
        sc = cluster_mean({i: list(r.values()) for i, r in c.items()}).mean
        sg = cluster_mean({i: list(r.values()) for i, r in g.items()}).mean
        lines.append(f"- repeat {suffix or '1'}: code {sc:.3f}, guided {sg:.3f}; difference {fmt(d.diff)} "
                     f"[{fmt(lo)}, {fmt(hi)}]")

    # item difficulty over every rental run that saw the same seed and ticket
    seen: dict[tuple[int, str, str], list[float]] = defaultdict(list)
    for t in new.values():
        for k, x in flat(t).items():
            seen[k].append(float(x))
    items = {k: v for k, v in seen.items() if len(v) >= 5}
    always = sum(1 for v in items.values() if min(v) == 1.0)
    never = sum(1 for v in items.values() if max(v) == 0.0)
    by_kind: dict[str, list[float]] = defaultdict(list)
    for (_, _, kind), v in items.items():
        by_kind[kind].append(float(np.mean(v)))
    lines += ["", "## Item difficulty (tickets seen in at least five rental runs, all arms, v2)", "",
              f"{len(items)} tickets: {always} passed by every run ({always / max(len(items), 1):.0%}), {never} "
              f"failed by every run ({never / max(len(items), 1):.0%}), "
              f"{len(items) - always - never} that separate runs. Tickets every run passes or fails cannot tell two "
              "arms apart; they only add to the denominator.", "",
              "| request type | tickets | mean pass rate | tickets with pass rate below 0.5 |",
              "| --- | --- | --- | --- |"]
    for kind, rates in sorted(by_kind.items(), key=lambda kv: float(np.mean(kv[1]))):
        lines.append(f"| {kind} | {len(rates)} | {np.mean(rates):.2f} | {sum(1 for r in rates if r < 0.5)} |")

    costs = {arm: float(np.mean([float((v.get("usage") or {}).get("cost_usd", 0.0)) for v in verdicts[arm].values()]))
             for arm in RENTAL}
    scores = {arm: cluster_mean({i: list(r.values()) for i, r in new[arm].items()}).mean for arm in RENTAL}
    dom = pareto({a: (costs[a], scores[a]) for a in RENTAL})
    lines += ["", "## Cost against quality (rental arms, v2)", "",
              "| arm | cost per run ($) | CuP share | dominated by |", "| --- | --- | --- | --- |"]
    for arm in sorted(RENTAL, key=lambda a: costs[a]):
        lines.append(f"| {arm} | {costs[arm]:.4f} | {scores[arm]:.3f} | {', '.join(dom[arm]) or '-'} |")
    return lines


def reactor_section(store: Store) -> list[str]:
    lines = ["", "## Reactor (T16, T17): one outcome per run, paired by seed", "",
             "Each run is its own cluster, so the old exact McNemar test already had the right unit. Added: the paired "
             "difference of the rate with a seed-bootstrap interval, and the MDE of that design at the observed share "
             "of discordant seeds (80% power, alpha 0.05).", "",
             "| task | base -> arm | outcome | base | arm | fixed / broken | McNemar p | difference [95% bootstrap] "
             "| MDE | holds? |", "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for task, base, arm in REACTOR_PAIRS:
        try:
            b, a = load(store, base), load(store, arm)
        except (SystemExit, ValueError, KeyError):
            b, a = {}, {}
        keys = sorted(set(b) & set(a))
        if not keys:
            lines.append(f"| {task} | {base} -> {arm} | (no stored runs) | | | | | | | |")
            continue
        for name in OUTCOMES:
            fn = BINARY[name]
            bb = {k[3]: fn(b[k][1], b[k][2]) for k in keys}
            aa = {k[3]: fn(a[k][1], a[k][2]) for k in keys}
            r = paired_binary(bb, aa)
            if r.arm_only + r.base_only == 0 and name != "success":
                continue
            d = paired_cluster_diff({i: {"x": float(bb[i])} for i in bb}, {i: {"x": float(aa[i])} for i in aa})
            mde = mde_mcnemar(r.n, max(r.arm_only + r.base_only, 1) / r.n)
            sig_old = r.mcnemar_p < 0.05
            sig_new = d.boot_low > 0 or d.boot_high < 0
            verdict = ("holds" if sig_old and sig_new else "weakens" if sig_old else
                       "cannot tell" if abs(d.diff) < mde else "borderline")
            lines.append(f"| {task} | {base} -> {arm} | {name} | {r.both + r.base_only}/{r.n} | "
                         f"{r.both + r.arm_only}/{r.n} | {r.arm_only} / {r.base_only} | {r.mcnemar_p:.3f} | "
                         f"{fmt(d.diff)} [{fmt(d.boot_low)}, {fmt(d.boot_high)}] | {mde:.2f} | {verdict} |")
    return lines


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--runs-dir", default="runs")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    store = Store(Path(args.runs_dir) / "hb.sqlite")
    old, new, verdicts = rental(store)
    lines = ["# Clustered error bars, power and repeat reliability for the published comparisons", "",
             "Written by scripts/reanalyze.py from the stored runs, no model calls. Method: Evan Miller, "
             "\"Adding Error Bars to Evals\" (arXiv 2411.00640): cluster on the unit that was randomised (the run's "
             "seed), compare arms through paired differences, and say how large a difference the design could have "
             "detected.", ""]
    lines += rental_section(old, new, verdicts)
    lines += reliability_section(new, verdicts)
    lines += reactor_section(store)
    text = "\n".join(lines) + "\n"
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text)
    print(text)


if __name__ == "__main__":
    main()
