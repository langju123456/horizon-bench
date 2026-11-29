"""Branching from a mid-run state (hb branch): the prefix is the stored run, the rest is a scripted policy."""

from __future__ import annotations

from typing import Any

import pytest

from conftest import make_spec
from horizon_bench.branch import branch, branch_run, decision_step
from horizon_bench.runner import Runner
from horizon_bench.store import Store


def stored(policy: str, seed: int = 3, family: str = "rental", **kw: Any) -> tuple[Store, str]:
    store = Store(":memory:")
    spec = make_spec(policy, horizon=60, seed=seed, family=family, **kw)
    Runner(store, runs_dir=None).start(spec)
    return store, spec.run_id


def same(a: dict[str, Any], b: dict[str, Any]) -> bool:
    return {k: v for k, v in a.items() if k != "run_id"} == {k: v for k, v in b.items() if k != "run_id"}


@pytest.mark.parametrize("policy", ["careful", "naive"])
def test_branching_at_zero_with_the_same_policy_reproduces_the_run(policy: str) -> None:
    store, run_id = stored(policy)
    verdict, records = branch_run(store, run_id, 0, policy)
    assert same(verdict, store.verdict(run_id) or {})
    assert records == store.records(run_id)


@pytest.mark.parametrize("family,policy,other", [("rental", "naive", "careful"), ("reactor", "naive", "pid")])
def test_branching_at_the_end_reproduces_the_stored_verdict(family: str, policy: str, other: str) -> None:
    store, run_id = stored(policy, family=family)
    records = store.records(run_id)
    assert same(branch(store, run_id, len(records), other), store.verdict(run_id) or {})


def test_a_naive_run_handed_to_careful_early_succeeds_and_late_does_not() -> None:
    store, run_id = stored("naive")
    assert not (store.verdict(run_id) or {})["success"]
    assert branch(store, run_id, 1, "careful")["success"]
    assert not branch(store, run_id, decision_step(store.records(run_id)), "careful", extra_steps=60)["success"]


def test_the_cut_point_is_the_finish_call_or_the_end_of_the_shift() -> None:
    store, run_id = stored("careful")
    records = store.records(run_id)
    cut = decision_step(records)
    assert records[cut]["tool"] == "finish" and all(r["agent_active"] for r in records[: cut + 1])


def test_an_unknown_policy_is_refused() -> None:
    store, run_id = stored("naive")
    with pytest.raises(KeyError):
        branch(store, run_id, 3, "nope")
