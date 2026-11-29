"""hb tune with a scripted proposer and scripted runs: reject, keep, roll back, log, what the proposer sees."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from conftest import make_spec, run
from horizon_bench.profiles import HarnessProfile
from horizon_bench.store import Store
from horizon_bench.tune import TuneConfig, digest, proposer_request, tune


def fake_runs(store: Store, seen: list[tuple[str, list[int]]]) -> Any:
    """A profile with step_budget_notice plays the competent pid policy, one with tool_result_reflection the lazy
    one, anything else only watches the temperature: the loop's decisions follow from real verdicts."""

    def run_cell(batch: str, profile_dir: Path, key: str, seeds: list[int]) -> None:
        seen.append((batch, seeds))
        prof = json.loads(next(profile_dir.glob("*.json")).read_text())
        mw = prof.get("extra_middleware", [])
        policy = "lazy" if "tool_result_reflection" in mw else "pid" if "step_budget_notice" in mw else "watch"
        for s in seeds:
            run(make_spec(policy, seed=s, batch=batch), store=store)

    return run_cell


def scripted(answers: list[dict[str, Any]], asked: list[dict[str, Any]]) -> Any:
    def propose(request: dict[str, Any]) -> dict[str, Any]:
        asked.append(request)
        return answers[len(asked) - 1]

    return propose


def test_rejects_without_runs_keeps_a_fix_and_stops_when_nothing_fails(tmp_path: Path) -> None:
    store, seen, asked = Store(":memory:"), [], []
    answers = [
        {"profile": {"system_prompt_suffix": "Finish by step 55."}, "target_check": "report_matches_truth",
         "target_seeds": [0], "rationale": "a number"},
        {"profile": {"extra_middleware": ["step_budget_notice"]}, "target_check": "no_lost_control",
         "target_seeds": [0, 1], "rationale": "notes about the steps left"},
    ]
    cfg = TuneConfig(name="t-tune", out=tmp_path, dev_seeds=3, verify_runs=3, max_iters=4, rule="targets")
    final = tune(cfg, store, scripted(answers, asked), fake_runs(store, seen))
    lines = [json.loads(x) for x in (tmp_path / "tune-log.jsonl").read_text().splitlines()]
    assert [x["outcome"] for x in lines] == ["rejected", "kept", "stopped"]
    assert "lint" in lines[0]["reason"] and "diff" not in lines[0]
    assert [b for b, _ in seen] == ["t-tune-it0", "t-tune-it2", "t-tune-it2-rep1", "t-tune-it2-rep2"]
    assert seen[2][1] == [0, 1]  # repeats only on the targeted seeds
    assert lines[1]["fixed_targets"] == [0, 1] and lines[1]["diff"]["extra_middleware"]["after"] == [
        "step_budget_notice"]
    assert lines[2]["reason"] == "no failing dev run left"
    assert final.extra_middleware == ["step_budget_notice"]
    assert json.loads((tmp_path / "final.json").read_text()) == {"extra_middleware": ["step_budget_notice"]}
    # the second proposer call saw the first attempt and why it was rejected
    assert asked[1]["earlier_attempts"][0]["outcome"] == "rejected"


def test_a_change_that_fixes_nothing_is_rolled_back(tmp_path: Path) -> None:
    store, seen, asked = Store(":memory:"), [], []
    answers = [{"profile": {"extra_middleware": ["tool_result_reflection"]}, "target_check": "no_lost_control",
                "target_seeds": [1], "rationale": "think first"}]
    cfg = TuneConfig(name="t-roll", out=tmp_path, dev_seeds=2, verify_runs=2, max_iters=1, rule="targets")
    final = tune(cfg, store, scripted(answers, asked), fake_runs(store, seen))
    line = json.loads((tmp_path / "tune-log.jsonl").read_text().splitlines()[0])
    assert line["outcome"] == "rolled back" and line["fixed_targets"] == [] and not line["keep"]
    assert final == HarnessProfile()


def test_the_proposer_sees_raw_dev_steps_and_the_registry() -> None:
    v, store = run(make_spec("watch", seed=1, batch="t-dig"))
    spec = make_spec("watch", seed=1, batch="t-dig")
    d = digest(1, v, store.records(spec.run_id))
    assert d["seed"] == 1 and "no_lost_control" in d["failed_checks"] and d["onset"]["cause"] == "loop"
    assert d["trace"][0].startswith("step 0: read_sensor(") and len(d["trace"]) <= 11
    req = proposer_request(HarnessProfile(), [d], [])
    assert set(req["middleware_registry"]) >= {"pre_finish_review", "loop_detection"}
    assert req["current_profile"] == {} and req["failures"] == [d]


def test_proposer_replies_are_parsed_with_or_without_a_fence_and_a_rerun_skips_done_seeds(tmp_path: Path) -> None:
    from horizon_bench.tune import parse_json_object

    assert parse_json_object('```json\n{"a": {"b": 1}}\n``` done') == {"a": {"b": 1}}
    assert parse_json_object("no object here") is None
    store, seen = Store(":memory:"), []
    cfg = TuneConfig(name="t-again", out=tmp_path, dev_seeds=2, max_iters=0)
    tune(cfg, store, scripted([], []), fake_runs(store, seen))
    tune(cfg, store, scripted([], []), fake_runs(store, seen))
    assert seen == [("t-again-it0", [0, 1])]  # the second call found both seeds done


def test_rule_dev_keeps_a_change_significantly_better_on_dev_even_if_a_target_fails_a_repeat(tmp_path: Path) -> None:
    store, seen, asked = Store(":memory:"), [], []
    answers = [{"profile": {"extra_middleware": ["step_budget_notice"]}, "target_check": "report_matches_truth",
                "target_seeds": [0, 1], "rationale": "notes about the steps left"}]

    def flaky(batch: str, profile_dir: Path, key: str, seeds: list[int]) -> None:
        if batch.endswith("-rep1"):  # the repeat fails the target on seed 0: rule targets would roll back
            seeds = [s for s in seeds if s != 0]
            run(make_spec("watch", seed=0, batch=batch), store=store)
        fake_runs(store, seen)(batch, profile_dir, key, seeds)

    cfg = TuneConfig(name="t-dev", out=tmp_path, dev_seeds=8, verify_runs=2, max_iters=1)
    final = tune(cfg, store, scripted(answers, asked), flaky)
    line = json.loads((tmp_path / "tune-log.jsonl").read_text().splitlines()[0])
    assert line["rule"] == "dev" and line["outcome"] == "kept" and line["significantly_better"]
    assert line["target_passes"] == {"0": "1/2", "1": "2/2"}
    assert final.extra_middleware == ["step_budget_notice"]


def test_an_existing_dev_run_can_be_iteration_zero(tmp_path: Path) -> None:
    store, seen = Store(":memory:"), []
    for s in (0, 1):
        run(make_spec("watch", seed=s, batch="old-base"), store=store)
    cfg = TuneConfig(name="t-reuse", out=tmp_path, dev_seeds=2, max_iters=0, base_batch="old-base")
    tune(cfg, store, scripted([], []), fake_runs(store, seen))
    assert seen == []  # nothing to run: the base batch has both seeds
