"""Statistics for comparing two arms of an experiment run on the same seeds.

Every comparison in this repo pairs runs by seed: the same seed means the same disturbance schedule, so the only
difference between the two runs is the arm (a lever, a model, a harness setting). Pairing removes the seed-to-seed
variance that an unpaired comparison would have to average out, which matters at the small n these runs have.

* ``wilson``          confidence interval of one success rate (stays inside [0, 1] at k = 0 or k = n).
* ``paired_binary``   the 2x2 table of a pass/fail outcome over paired seeds and an exact McNemar test: only the
                      discordant seeds (passed in one arm, failed in the other) carry information.
* ``paired_bootstrap`` confidence interval of the mean paired difference of a numeric metric, resampling seeds.
* ``n_per_arm``       seeds per arm needed to detect a difference between two success rates (unpaired formula,
                      an upper bound on what a paired design needs).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from statistics import NormalDist

import numpy as np


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


@dataclass(frozen=True)
class PairedBinary:
    n: int
    both: int  # passed in both arms
    base_only: int  # passed with the base arm, failed with the other: the other arm made it worse
    arm_only: int  # failed with the base arm, passed with the other: the other arm fixed it
    neither: int

    @property
    def net(self) -> int:
        return self.arm_only - self.base_only

    @property
    def mcnemar_p(self) -> float:
        """Exact two-sided McNemar test: under no difference each discordant seed is a fair coin."""
        d = self.base_only + self.arm_only
        if d == 0:
            return 1.0
        k = min(self.base_only, self.arm_only)
        tail = sum(math.comb(d, i) for i in range(k + 1)) / 2**d
        return min(1.0, 2 * tail)


def paired_binary(base: dict[int, bool], arm: dict[int, bool]) -> PairedBinary:
    keys = sorted(set(base) & set(arm))
    both = sum(1 for s in keys if base[s] and arm[s])
    base_only = sum(1 for s in keys if base[s] and not arm[s])
    arm_only = sum(1 for s in keys if arm[s] and not base[s])
    return PairedBinary(len(keys), both, base_only, arm_only, len(keys) - both - base_only - arm_only)


def paired_bootstrap(base: dict[int, float], arm: dict[int, float], resamples: int = 10_000,
                     seed: int = 0, level: float = 0.95) -> tuple[float, float, float]:
    """(mean of arm - base, low, high) over seeds present in both, resampling whole seeds."""
    keys = sorted(set(base) & set(arm))
    if not keys:
        return (float("nan"), float("nan"), float("nan"))
    diff = np.array([arm[s] - base[s] for s in keys], dtype=float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(diff), size=(resamples, len(diff)))
    means = diff[idx].mean(axis=1)
    lo, hi = np.quantile(means, [(1 - level) / 2, 1 - (1 - level) / 2])
    return (float(diff.mean()), float(lo), float(hi))


def n_per_arm(p_base: float, p_arm: float, alpha: float = 0.05, power: float = 0.8) -> int:
    """Seeds per arm to detect p_base vs p_arm with a two-sided two-proportion z test."""
    if p_base == p_arm:
        raise ValueError("the two rates must differ")
    z_a = NormalDist().inv_cdf(1 - alpha / 2)
    z_b = NormalDist().inv_cdf(power)
    p_bar = (p_base + p_arm) / 2
    num = (z_a * math.sqrt(2 * p_bar * (1 - p_bar)) +
           z_b * math.sqrt(p_base * (1 - p_base) + p_arm * (1 - p_arm))) ** 2
    return math.ceil(num / (p_base - p_arm) ** 2)
