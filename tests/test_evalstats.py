"""Clustered error bars, paired differences, power and agreement against hand-computed small cases."""

from __future__ import annotations

import math

import pytest

from horizon_bench.evalstats import (
    cluster_mean,
    fleiss_kappa,
    icc,
    kappa,
    mde_mcnemar,
    mde_paired,
    paired_cluster_diff,
    pareto,
    t_quantile,
)


def test_clustered_error_is_larger_when_items_move_together() -> None:
    r = cluster_mean({"a": [1, 1], "b": [0, 0]})
    assert r.mean == 0.5
    assert r.se_naive == pytest.approx(math.sqrt(1 / 3) / 2)
    assert r.se_cluster == pytest.approx(0.5)  # residual totals +1, -1; 2/1 * 2 / 16
    assert r.design_effect == pytest.approx(3.0)


def test_one_item_per_cluster_gives_the_naive_error() -> None:
    r = cluster_mean({i: [v] for i, v in enumerate([1, 0, 1, 0])})
    assert r.se_cluster == pytest.approx(r.se_naive)


def test_icc_is_one_for_identical_items_and_negative_for_split_clusters() -> None:
    assert icc({"a": [1, 1], "b": [0, 0]}) == pytest.approx(1.0)
    assert icc({"a": [1, 0], "b": [1, 0]}) == pytest.approx(-1.0)


def test_paired_difference_clusters_on_the_seed() -> None:
    base = {"s1": {"t1": 0, "t2": 0}, "s2": {"t1": 1}}
    arm = {"s1": {"t1": 1, "t2": 1}, "s2": {"t1": 1, "t9": 0}}  # t9 has no partner and is dropped
    r = paired_cluster_diff(base, arm, resamples=2000)
    assert r.n_items == 3 and r.n_clusters == 2
    assert r.diff == pytest.approx(2 / 3)
    assert r.se_cluster == pytest.approx(4 / 9)  # residuals +2/3, -2/3; 2/1 * (8/9) / 9


def test_t_quantiles_match_tables() -> None:
    assert t_quantile(0.975, 29) == pytest.approx(2.0452, abs=2e-3)
    assert t_quantile(0.975, 10) == pytest.approx(2.2281, abs=2e-3)
    assert t_quantile(0.975, 4) == pytest.approx(2.7764, abs=2e-2)


def test_power_formulas() -> None:
    assert mde_mcnemar(30, 0.3) == pytest.approx((1.95996 + 0.84162) * 0.1, rel=1e-4)
    assert mde_paired(30, 8, 0.5, 0.0) == pytest.approx(2.80158 * math.sqrt(0.5 / 240), rel=1e-4)
    # clustering widens it, pairing narrows it
    assert mde_paired(30, 8, 0.5, 0.2) > mde_paired(30, 8, 0.5, 0.0) > mde_paired(30, 8, 0.5, 0.0, rho=0.5)


def test_agreement() -> None:
    assert kappa([True, False, True], [True, False, True]) == pytest.approx(1.0)
    assert kappa([True, False], [False, True]) == pytest.approx(-1.0)
    assert fleiss_kappa([[True, True, True], [False, False, False]]) == pytest.approx(1.0)


def test_pareto_lists_who_dominates() -> None:
    d = pareto({"A": (1.0, 0.5), "B": (2.0, 0.4), "C": (2.0, 0.6)})
    assert sorted(d["B"]) == ["A", "C"] and d["A"] == [] and d["C"] == []


def test_clustered_p_value_near_the_normal_tail() -> None:
    base = {i: {"x": 0.0} for i in range(400)}
    arm = {i: {"x": float(i % 2)} for i in range(400)}
    r = paired_cluster_diff(base, arm, resamples=500)
    assert 0.0 < r.p_cluster < 1e-6
