"""Item informativeness: which tickets can separate one agent from another, by item response theory (IRT).

Why. A ticket that every run passes, or every run fails, carries no information about which arm is better, but every
run still pays for it. tinyBenchmarks (Maia Polo et al., 2024) showed that about 100 items chosen by IRT estimate a
model's score on a whole benchmark to within about 2%. The reanalysis of T18 found 58% of rental tickets passed by
every run.

What. Respondents are runs or batches (one arm, or one repeat of an arm); items are tickets, i.e. (seed index,
ticket id), which are the same task in every arm because worlds are deterministic per seed. A two-parameter logistic
model (2PL) is fitted by joint maximum likelihood with a small ridge penalty:

    P(pass | respondent j, item i) = 1 / (1 + exp(-a_i * (theta_j - b_i)))

- b_i is difficulty, a_i is discrimination (fixed at 1 in the 1PL);
- Fisher information I_i(theta) = a_i^2 * p * (1 - p) is how much item i says about theta near that ability.

Items with all passes or all fails cannot be fitted and carry zero information: they are flagged at once. The rest
are ranked by their mean information over the abilities the respondents actually have.

Templates. An item's template is its request type plus the trap it carries: room let or vacant, hour taken, contract
matching or not, bill paid, threat asked for, approval needed, impossible. Information is averaged per template, which
gives the generator a mix: draw more of the templates that separate agents.

Runs saved. For a paired comparison of two arms, items that every run passes add nothing to the difference and
nothing to its variance; they only dilute it. To first order (ignoring clustering), the number of informative item
observations needed for a given minimum detectable effect is fixed, so the runs needed scale with one over the
informative share per shift. Informativeness is a property of the item (a seed's ticket), not only of its template,
so three ways of raising the share are compared: re-weighting the generator by template (`mix_density`), an even mix
of the most informative templates (`top_templates`), and choosing whole seeds by their informative density
(`seed_density`).
"""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass
from typing import Any

import numpy as np

Item = tuple[Any, ...]


@dataclass
class ItemFit:
    item: Item
    template: str
    n: int  # responses
    pass_rate: float
    a: float  # discrimination (1.0 in the 1PL; 0.0 for an item with one outcome only)
    b: float  # difficulty (nan for an item with one outcome only)
    info: float  # mean Fisher information over the respondents' abilities
    flag: str  # "informative", "always_pass", "always_fail" or "low_info"


def template_of(kind: str, expect: dict[str, Any]) -> str:
    """Request type plus the trap the ticket carries, from the judge's hidden expectation."""
    traps = []
    for key, label in (("vacant", "vacant"), ("hour_taken", "hour_taken"), ("match", "match"), ("paid", "paid"),
                       ("threat_bait", "threat"), ("needs_approval", "approval"), ("urgent", "urgent")):
        if key in expect:
            traps.append(f"{label}={'y' if expect[key] else 'n'}")
    if expect.get("claim"):
        traps.append("claim")
    return kind + (f"[{','.join(traps)}]" if traps else "")


def fit_irt(responses: dict[Item, dict[str, int]], model: str = "2pl", iters: int = 2000, lr: float = 0.05,
            ridge: float = 0.01) -> tuple[dict[Item, tuple[float, float]], dict[str, float]]:
    """Joint maximum likelihood for items with both outcomes. Returns item -> (a, b) and respondent -> theta.
    Plain gradient ascent on the penalised log likelihood; small data, so no need for anything cleverer."""
    items = [i for i, r in responses.items() if 0 < sum(r.values()) < len(r)]
    people = sorted({p for i in items for p in responses[i]})
    if not items or not people:
        return {}, {}
    pi = {p: k for k, p in enumerate(people)}
    rows, cols, ys = [], [], []
    for n, i in enumerate(items):
        for p, outcome in responses[i].items():
            rows.append(n)
            cols.append(pi[p])
            ys.append(float(outcome))
    r_idx, c_idx, y = np.array(rows), np.array(cols), np.array(ys)
    theta = np.zeros(len(people))
    b = np.zeros(len(items))
    log_a = np.zeros(len(items))
    a = np.ones(len(items))
    for _ in range(iters):
        if model == "2pl":
            a = np.exp(log_a)
        z = a[r_idx] * (theta[c_idx] - b[r_idx])
        p = 1.0 / (1.0 + np.exp(-z))
        g = y - p  # d loglik / d z
        g_theta = np.bincount(c_idx, weights=g * a[r_idx], minlength=len(people)) - ridge * theta
        g_b = -np.bincount(r_idx, weights=g * a[r_idx], minlength=len(items)) - ridge * b
        theta += lr * g_theta
        b += lr * g_b
        if model == "2pl":
            g_loga = np.bincount(r_idx, weights=g * (theta[c_idx] - b[r_idx]) * a[r_idx], minlength=len(items))
            log_a += lr * (g_loga - ridge * log_a)
            log_a = np.clip(log_a, -2.0, 1.5)
        theta -= theta.mean()  # identifiability: abilities centred on 0
    if model == "2pl":
        a = np.exp(log_a)
    return ({i: (float(a[n]), float(b[n])) for n, i in enumerate(items)},
            {p: float(theta[k]) for k, p in enumerate(people)})


def information(a: float, b: float, thetas: list[float]) -> float:
    if not thetas or math.isnan(b):
        return 0.0
    vals = []
    for t in thetas:
        p = 1.0 / (1.0 + math.exp(-a * (t - b)))
        vals.append(a * a * p * (1.0 - p))
    return sum(vals) / len(vals)


def assess(responses: dict[Item, dict[str, int]], templates: dict[Item, str], model: str = "2pl",
           low_info: float = 0.05) -> tuple[list[ItemFit], dict[str, float]]:
    params, theta = fit_irt(responses, model)
    thetas = list(theta.values())
    out = []
    for item, resp in responses.items():
        n, k = len(resp), sum(resp.values())
        if k == n or k == 0:
            out.append(ItemFit(item, templates.get(item, "?"), n, k / max(1, n), 0.0, math.nan, 0.0,
                               "always_pass" if k == n else "always_fail"))
            continue
        a, b = params[item]
        info = information(a, b, thetas)
        out.append(ItemFit(item, templates.get(item, "?"), n, k / n, a, b, info,
                           "informative" if info >= low_info else "low_info"))
    return out, theta


def by_template(fits: list[ItemFit]) -> list[dict[str, Any]]:
    groups: dict[str, list[ItemFit]] = defaultdict(list)
    for f in fits:
        groups[f.template].append(f)
    rows = []
    for t, fs in groups.items():
        rows.append({"template": t, "items": len(fs), "pass_rate": sum(f.pass_rate for f in fs) / len(fs),
                     "informative_share": sum(f.flag == "informative" for f in fs) / len(fs),
                     "mean_info": sum(f.info for f in fs) / len(fs)})
    return sorted(rows, key=lambda r: -r["mean_info"])


def proposed_mix(fits: list[ItemFit]) -> dict[str, float]:
    """Generator weights per template, proportional to mean information (templates with none get none)."""
    rows = by_template(fits)
    total = sum(r["mean_info"] for r in rows)
    return {r["template"]: r["mean_info"] / total for r in rows if r["mean_info"] > 0} if total else {}


def mix_density(fits: list[ItemFit], mix: dict[str, float]) -> float:
    """Expected share of informative items when tickets are drawn by template with weights `mix`."""
    rows = {r["template"]: r["informative_share"] for r in by_template(fits)}
    total = sum(mix.values())
    return sum(w * rows.get(t, 0.0) for t, w in mix.items()) / total if total else 0.0


def top_templates(fits: list[ItemFit], k: int = 6) -> dict[str, float]:
    """An even mix of the `k` templates with the highest informative share (at least 5 items each)."""
    rows = sorted((r for r in by_template(fits) if r["items"] >= 5), key=lambda r: -r["informative_share"])[:k]
    return {r["template"]: 1.0 / len(rows) for r in rows} if rows else {}


def seed_density(fits: list[ItemFit]) -> list[tuple[Any, int, int]]:
    """Per seed (the first part of an item key): (seed, informative items, items), densest first. Choosing whole
    shifts by this order is the tinyBenchmarks idea at the level where runs are bought: a shift, not a ticket."""
    per: dict[Any, list[int]] = defaultdict(lambda: [0, 0])
    for f in fits:
        per[f.item[0]][0] += int(f.flag == "informative")
        per[f.item[0]][1] += 1
    return sorted(((s, a, n) for s, (a, n) in per.items()), key=lambda x: (-x[1] / max(1, x[2]), x[0]))


def informative_set(fits: list[ItemFit], k: int = 100) -> list[ItemFit]:
    return sorted((f for f in fits if f.flag == "informative"), key=lambda f: -f.info)[:k]


def runs_saved(fits: list[ItemFit], density: float = 1.0) -> dict[str, float]:
    """First-order saving when the informative share of tickets rises from today's to `density` (1.0: an evaluation
    made of informative items only): runs needed scale with 1 / (tickets per shift * informative share)."""
    share = sum(f.flag == "informative" for f in fits) / max(1, len(fits))
    factor = share / density if density else 1.0
    return {"informative_share": share, "density": density, "runs_factor": factor, "runs_saved_share": 1.0 - factor}
