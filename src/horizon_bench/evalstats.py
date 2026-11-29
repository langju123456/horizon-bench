"""Error bars for evals whose items come in clusters (Evan Miller, "Adding Error Bars to Evals", arXiv 2411.00640).

In this repo one run is one shift: the tickets (or alarms, events) of one run share a seed, a model trajectory and a
context, so they are not independent. Treating them as independent understates the standard error; Miller reports
clustered errors on popular evals over three times the naive ones. Everything here clusters on the run (the unit
that was randomised: the seed), and compares two arms through paired differences, which removes the variance the
two arms share on the same seed.

* ``cluster_mean``        mean over all items, with the naive and the clustered (CR1) standard error and the design
                          effect (clustered variance over naive variance).
* ``icc``                 one-way ANOVA intra-cluster correlation, unequal cluster sizes allowed.
* ``paired_cluster_diff`` arm minus base over items matched inside each cluster: the mean paired difference, its
                          CR1 standard error, a t interval on G - 1 degrees of freedom, and a cluster-bootstrap one.
* ``mde_paired``          the smallest true difference a paired, clustered design detects with the given power.
* ``mde_mcnemar``         the same for one pass/fail outcome per run (the reactor comparisons).
* ``kappa`` / ``fleiss_kappa`` agreement between repeats of the same arm on the same items.
* ``pareto``              which arms are dominated on (cost, score) (Kapoor et al., "AI Agents That Matter").
"""

from __future__ import annotations

import math
from collections.abc import Hashable, Mapping, Sequence
from dataclasses import dataclass
from statistics import NormalDist

import numpy as np

Z = NormalDist()


def t_quantile(p: float, df: float) -> float:
    """Student t quantile by the Cornish-Fisher expansion (Hill 1970); error below 1e-3 for df >= 4."""
    if df <= 0:
        return float("nan")
    z = Z.inv_cdf(p)
    if math.isinf(df):
        return z
    g1 = (z**3 + z) / 4
    g2 = (5 * z**5 + 16 * z**3 + 3 * z) / 96
    g3 = (3 * z**7 + 19 * z**5 + 17 * z**3 - 15 * z) / 384
    g4 = (79 * z**9 + 776 * z**7 + 1482 * z**5 - 1920 * z**3 - 945 * z) / 92160
    return z + g1 / df + g2 / df**2 + g3 / df**3 + g4 / df**4


@dataclass(frozen=True)
class ClusterMean:
    mean: float
    n_items: int
    n_clusters: int
    se_naive: float
    se_cluster: float

    @property
    def design_effect(self) -> float:
        return (self.se_cluster / self.se_naive) ** 2 if self.se_naive > 0 else float("nan")

    def ci(self, level: float = 0.95) -> tuple[float, float]:
        t = t_quantile(0.5 + level / 2, self.n_clusters - 1)
        return (self.mean - t * self.se_cluster, self.mean + t * self.se_cluster)


def cluster_mean(clusters: Mapping[Hashable, Sequence[float]]) -> ClusterMean:
    """Item-level mean (sum over all items / number of items) with the CR1 sandwich standard error clustered on the
    keys: residual totals per cluster, scaled by G / (G - 1)."""
    groups = [np.asarray(v, dtype=float) for v in clusters.values() if len(v)]
    n = sum(len(g) for g in groups)
    g_count = len(groups)
    if n == 0:
        return ClusterMean(float("nan"), 0, 0, float("nan"), float("nan"))
    allv = np.concatenate(groups)
    mean = float(allv.mean())
    se_naive = float(allv.std(ddof=1) / math.sqrt(n)) if n > 1 else float("nan")
    if g_count < 2:
        return ClusterMean(mean, n, g_count, se_naive, float("nan"))
    resid = np.array([float((g - mean).sum()) for g in groups])
    var = g_count / (g_count - 1) * float((resid**2).sum()) / n**2
    return ClusterMean(mean, n, g_count, se_naive, math.sqrt(var))


def icc(clusters: Mapping[Hashable, Sequence[float]]) -> float:
    """ICC(1) from a one-way ANOVA with unequal cluster sizes (m0 = (N - sum n_i^2 / N) / (G - 1)). Can be negative
    when clusters vary less than chance; reported as is."""
    groups = [np.asarray(v, dtype=float) for v in clusters.values() if len(v)]
    g_count = len(groups)
    n = sum(len(g) for g in groups)
    if g_count < 2 or n <= g_count:
        return float("nan")
    grand = float(np.concatenate(groups).mean())
    ssb = sum(len(g) * (float(g.mean()) - grand) ** 2 for g in groups)
    ssw = sum(float(((g - g.mean()) ** 2).sum()) for g in groups)
    msb = ssb / (g_count - 1)
    msw = ssw / (n - g_count)
    m0 = (n - sum(len(g) ** 2 for g in groups) / n) / (g_count - 1)
    denom = msb + (m0 - 1) * msw
    return float((msb - msw) / denom) if denom > 0 else float("nan")


@dataclass(frozen=True)
class PairedDiff:
    diff: float  # mean of arm - base over matched items
    n_items: int
    n_clusters: int
    se_naive: float
    se_cluster: float
    boot_low: float
    boot_high: float

    def ci(self, level: float = 0.95) -> tuple[float, float]:
        t = t_quantile(0.5 + level / 2, self.n_clusters - 1)
        return (self.diff - t * self.se_cluster, self.diff + t * self.se_cluster)

    @property
    def p_cluster(self) -> float:
        """Two-sided p of the clustered t statistic on G - 1 degrees of freedom (normal tail for G - 1 >= 30)."""
        if not self.se_cluster > 0:
            return 1.0 if self.diff == 0 else 0.0
        t = abs(self.diff / self.se_cluster)
        df = self.n_clusters - 1
        # t tail by inverting the quantile: bisection on t_quantile (monotone in p)
        lo, hi = 0.5, 1.0 - 1e-12
        for _ in range(80):
            mid = (lo + hi) / 2
            if t_quantile(mid, df) < t:
                lo = mid
            else:
                hi = mid
        return float(2 * (1 - lo))


def paired_cluster_diff(base: Mapping[Hashable, Mapping[Hashable, float]],
                        arm: Mapping[Hashable, Mapping[Hashable, float]],
                        resamples: int = 10_000, seed: int = 0) -> PairedDiff:
    """Items matched by key inside each cluster (seed); per-cluster sums of arm - base, CR1 standard error of their
    ratio mean, and a percentile bootstrap that resamples whole clusters."""
    sums, sizes, items = [], [], []
    for c in sorted(set(base) & set(arm), key=str):
        keys = sorted(set(base[c]) & set(arm[c]), key=str)
        if not keys:
            continue
        d = [float(arm[c][k]) - float(base[c][k]) for k in keys]
        sums.append(sum(d))
        sizes.append(len(d))
        items.extend(d)
    g_count, n = len(sums), sum(sizes)
    if n == 0:
        return PairedDiff(float("nan"), 0, 0, float("nan"), float("nan"), float("nan"), float("nan"))
    s, m = np.asarray(sums), np.asarray(sizes, dtype=float)
    diff = float(s.sum() / m.sum())
    se_naive = float(np.std(items, ddof=1) / math.sqrt(n)) if n > 1 else float("nan")
    if g_count < 2:
        return PairedDiff(diff, n, g_count, se_naive, float("nan"), float("nan"), float("nan"))
    resid = s - diff * m
    se = math.sqrt(g_count / (g_count - 1) * float((resid**2).sum()) / n**2)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, g_count, size=(resamples, g_count))
    boot = s[idx].sum(axis=1) / m[idx].sum(axis=1)
    lo, hi = np.quantile(boot, [0.025, 0.975])
    return PairedDiff(diff, n, g_count, se_naive, se, float(lo), float(hi))


def mde_paired(n_clusters: int, m: float, p: float, icc_value: float, rho: float = 0.0, alpha: float = 0.05,
               power: float = 0.8) -> float:
    """Minimum detectable difference of a share between two arms run on the same n_clusters seeds with m items
    each: Var(diff) = 2 p (1 - p) (1 - rho) * deff / (n m), deff = 1 + (m - 1) ICC, rho = correlation of one item's
    outcome across the two arms (pairing gain). Normal approximation."""
    deff = 1 + (m - 1) * max(icc_value, 0.0)
    var = 2 * p * (1 - p) * (1 - rho) * deff / (n_clusters * m)
    return (Z.inv_cdf(1 - alpha / 2) + Z.inv_cdf(power)) * math.sqrt(max(var, 0.0))


def mde_mcnemar(n: int, discordant_share: float, alpha: float = 0.05, power: float = 0.8) -> float:
    """Smallest difference p10 - p01 that a paired pass/fail comparison of n runs detects, given the share of runs
    whose outcome differs between the arms (Connor 1987, normal approximation)."""
    za, zb = Z.inv_cdf(1 - alpha / 2), Z.inv_cdf(power)
    return (za + zb) * math.sqrt(max(discordant_share, 1e-9) / n)


def kappa(a: Sequence[bool], b: Sequence[bool]) -> float:
    """Cohen's kappa of two binary ratings of the same items."""
    n = len(a)
    if n == 0 or n != len(b):
        return float("nan")
    po = sum(x == y for x, y in zip(a, b, strict=True)) / n
    pa, pb = sum(a) / n, sum(b) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return float((po - pe) / (1 - pe)) if pe < 1 else 1.0


def fleiss_kappa(ratings: Sequence[Sequence[bool]]) -> float:
    """Fleiss' kappa for binary outcomes, each item rated by the same number of repeats."""
    if not ratings:
        return float("nan")
    k = len(ratings[0])
    if k < 2 or any(len(r) != k for r in ratings):
        return float("nan")
    n = len(ratings)
    pos = np.array([sum(r) for r in ratings], dtype=float)
    neg = k - pos
    p_i = (pos * (pos - 1) + neg * (neg - 1)) / (k * (k - 1))
    p_bar = float(p_i.mean())
    q = float(pos.sum() / (n * k))
    pe = q * q + (1 - q) * (1 - q)
    return float((p_bar - pe) / (1 - pe)) if pe < 1 else 1.0


def pareto(points: Mapping[str, tuple[float, float]]) -> dict[str, list[str]]:
    """For each arm (cost, score), the arms that dominate it: no more cost, no less score, one of them strictly."""
    out: dict[str, list[str]] = {}
    for a, (ca, sa) in points.items():
        out[a] = [b for b, (cb, sb) in points.items()
                  if b != a and cb <= ca and sb >= sa and (cb < ca or sb > sa)]
    return out
