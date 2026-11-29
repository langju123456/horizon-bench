"""Several experiment cells writing one store at the same time, and the spend guard that reads it."""

from __future__ import annotations

import math
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import make_spec
from horizon_bench.compare import NUMERIC
from horizon_bench.report import policy_label
from horizon_bench.store import StaleWriter, Store

HB = [sys.executable, "-c", "import sys; from horizon_bench.cli import main; sys.exit(main())"]


def _step(store: Store, spec_batch: str, run_no: int, costs: list[float], finish: bool) -> None:
    spec = make_spec("pid", seed=run_no, batch=spec_batch)
    store.create_run(spec)
    for i, c in enumerate(costs):
        store.save_step(spec.run_id, {"step": i, "cost_usd": c}, {"step": i})
    if finish:
        store.finish_run(spec.run_id, {"success": True})


def test_spend_counts_finished_and_interrupted_runs_and_matches_the_prefix_literally(tmp_path: Path) -> None:
    store = Store(tmp_path / "hb.sqlite")
    _step(store, "ds_flash", 0, [0.25, 0.5], finish=True)
    _step(store, "ds_flash", 1, [1.0], finish=False)  # interrupted: its steps were still paid for
    _step(store, "dsXflash", 0, [7.0], finish=True)  # "_" in the prefix must not match any character
    _step(store, "qwen", 0, [9.0], finish=True)
    total, runs = store.spend("ds_")
    assert (round(total, 6), runs) == (1.75, 2)
    assert store.spend("nothing")[0] == 0.0


def test_hb_spend_raw_prints_a_number_for_scripts(tmp_path: Path) -> None:
    store = Store(tmp_path / "hb.sqlite")
    _step(store, "ds-a", 0, [0.125], finish=True)
    out = subprocess.run([*HB, "--runs-dir",
                          str(tmp_path), "spend", "--prefix", "ds-", "--raw"],
                         capture_output=True, text=True, check=True).stdout
    assert float(out) == 0.125


def test_parallel_hb_run_processes_share_one_store(tmp_path: Path) -> None:
    """Three cells at once, as the DeepSeek pipeline runs them: every run finishes, none is lost to a lock."""
    procs = [subprocess.Popen([*HB, "--runs-dir",
                               str(tmp_path), "run", "--policy", "pid", "--tools", "rich", "--horizon", "40",
                               "--seeds", "4", "--split", "dev", "--name", f"cell{i}"],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for i in range(3)]
    for p in procs:
        out, err = p.communicate(timeout=300)
        assert p.returncode == 0, err
        assert "runs succeeded" in out
    store = Store(tmp_path / "hb.sqlite")
    for i in range(3):
        assert len(store.runs([f"cell{i}"])) == 4


def test_thinking_mode_gets_its_own_report_row() -> None:
    off = make_spec("llm", llm={"model": "deepseek-flash", "thinking": "disabled"})
    on = make_spec("llm", llm={"model": "deepseek-flash", "thinking": "enabled"})
    plain = make_spec("llm", llm={"model": "deepseek-flash"})
    assert len({policy_label(off), policy_label(on), policy_label(plain)}) == 3
    assert policy_label(on).endswith("+think:enabled")


def test_steps_per_call_measures_tool_calls_sent_in_one_reply() -> None:
    f = NUMERIC["steps_per_call"]
    assert f({"agent_steps": 20, "usage": {"llm_calls": 4}}, []) == 5.0
    assert math.isnan(f({"agent_steps": 60, "usage": {"llm_calls": 0}}, []))  # scripted policy: not measured


def test_budget_prefix_stops_a_batch_on_money_spent_by_other_batches(tmp_path: Path) -> None:
    store = Store(tmp_path / "hb.sqlite")
    _step(store, "ds-other", 0, [2.0], finish=True)  # another cell already spent $2
    cmd = [*HB, "--runs-dir", str(tmp_path), "run",
           "--policy", "pid", "--horizon", "20", "--seeds", "2", "--name", "ds-new", "--budget-usd", "1.5"]
    alone = subprocess.run(cmd, capture_output=True, text=True)
    assert alone.returncode == 0  # this batch alone has spent nothing
    shared = subprocess.run([*cmd[:-4], "--name", "ds-new2", "--budget-usd", "1.5", "--budget-prefix", "ds-"],
                            capture_output=True, text=True)
    assert shared.returncode == 3 and "batches ds-*" in shared.stdout
    assert Store(tmp_path / "hb.sqlite").status(make_spec("pid", horizon=20, batch="ds-new2").run_id) is None


def test_two_processes_split_one_batch_by_seed_index(tmp_path: Path) -> None:
    base = [*HB, "--runs-dir", str(tmp_path), "run", "--policy", "pid", "--horizon", "20", "--name", "split"]
    procs = [subprocess.Popen([*base, "--seeds", "2"], stdout=subprocess.PIPE, text=True),
             subprocess.Popen([*base, "--seeds", "4", "--seed-from", "2"], stdout=subprocess.PIPE, text=True)]
    for p in procs:
        p.communicate(timeout=120)
        assert p.returncode == 0
    runs = Store(tmp_path / "hb.sqlite").runs(["split"])
    assert sorted(spec.seed_index for spec, _ in runs) == [0, 1, 2, 3]


def test_a_second_writer_of_the_same_run_is_fenced_off(tmp_path: Path) -> None:
    """Two lanes resumed one interrupted run at once: the session-event key caught it, but a step without events
    would have been overwritten silently. The checkpoint compare-and-set now stops the stale writer either way."""
    a, b = Store(tmp_path / "hb.sqlite"), Store(tmp_path / "hb.sqlite")
    spec = make_spec("pid", batch="fence")
    a.create_run(spec)
    for i in range(6):
        a.save_step(spec.run_id, {"step": i, "who": "a"}, {"step": i})
    with pytest.raises(StaleWriter):  # b loaded the checkpoint at step 4 and now saves step 5, already saved by a
        b.save_step(spec.run_id, {"step": 5, "who": "b"}, {"step": 5})
    with pytest.raises(StaleWriter):
        b.save_step(spec.run_id, {"step": 0, "who": "b"}, {"step": 0})
    assert [r["who"] for r in a.records(spec.run_id)] == ["a"] * 6
    a.save_step(spec.run_id, {"step": 6, "who": "a"}, {"step": 6})  # the writer that is current carries on
