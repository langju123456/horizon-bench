"""hb regress: a real drop fails, noise and a tolerated drop pass, lower-is-better flips, baselines round-trip."""

from __future__ import annotations

import json
from pathlib import Path

from conftest import make_spec, run
from horizon_bench.regress import decide, load_suite, run_suite
from horizon_bench.store import Store


def test_a_real_drop_regresses_noise_does_not() -> None:
    base = dict.fromkeys(range(30), 1.0)
    worse = {i: 0.0 if i < 20 else 1.0 for i in range(30)}  # 20 of 30 seeds lost
    noise = {i: 0.0 if i in (3, 17) else 1.0 for i in range(30)}  # two seeds lost: inside the interval
    assert decide(base, worse, threshold=0.1, resamples=2000)["status"] == "regressed"
    assert decide(base, noise, threshold=0.1, resamples=2000)["status"] == "pass"
    # a drop that is real but smaller than the tolerated one passes
    small = {i: 0.0 if i < 6 else 1.0 for i in range(30)}
    assert decide(base, small, threshold=0.25, resamples=2000)["status"] == "pass"
    assert decide(worse, base, threshold=0.1, resamples=2000)["status"] == "better"


def test_lower_is_better_outcomes_flip_the_sign() -> None:
    base = {i: 0.10 for i in range(20)}
    dearer = {i: 0.30 for i in range(20)}
    d = decide(base, dearer, threshold=0.05, sign=-1, resamples=2000)
    assert d["status"] == "regressed" and d["diff"] > 0  # reported as current - baseline


def test_suite_sets_a_baseline_then_catches_a_worse_policy(tmp_path: Path) -> None:
    store = Store(":memory:")
    for s in range(6):
        run(make_spec("pid", seed=s, batch="rg-good"), store=store)
        run(make_spec("watch", seed=s, batch="rg-bad"), store=store)
    suite = tmp_path / "suite.toml"
    suite.write_text('[[item]]\nname = "kept control"\nbatch = "rg-{tag}"\nseeds = "0:6"\n'
                     'metric = "control_kept"\nthreshold = 0.1\n')
    items, baseline = load_suite(suite), tmp_path / "baseline.json"
    text, code = run_suite(store, items, baseline, tag="good", set_baseline=True, resamples=500)
    assert code == 0 and "baseline set (6 seeds)" in text
    assert json.loads(baseline.read_text())["kept control"]["batch"] == "rg-good"
    text, code = run_suite(store, items, baseline, tag="good", resamples=500)
    assert code == 0 and "**pass**" in text
    text, code = run_suite(store, items, baseline, use={"kept control": "rg-bad"}, resamples=500)
    assert code == 1 and "**regressed**" in text
