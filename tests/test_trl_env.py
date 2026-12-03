"""The TRL training environment (`horizon_bench.trl_env`): same episode as the benchmark, one step per call."""

from __future__ import annotations

import inspect
import json
import math

import pytest

from horizon_bench.family import get_family
from horizon_bench.rlenv import HorizonEnv, rollout
from horizon_bench.trl_env import (
    EVAL_BIT,
    OVER,
    STAGES,
    VARIANTS,
    RentalShift,
    eval_seed,
    expert_episode,
    expert_spec,
    prompt_messages,
)


def _tools() -> list[str]:
    return [n for n, _ in inspect.getmembers(RentalShift, predicate=inspect.isfunction)
            if n not in ("reset", "get_reward", "observation") and not n.startswith("_")]


def test_public_methods_are_exactly_the_toolbox_tools() -> None:
    names = {s["function"]["name"] for s in RentalShift.TOOL_SCHEMAS}
    assert set(_tools()) == names
    assert "finish" in names and "list_tickets" in names
    report = next(s for s in RentalShift.TOOL_SCHEMAS if s["function"]["name"] == "finish")
    assert report["function"]["parameters"]["properties"]["report"]["type"] == "object"  # nested schema kept


@pytest.mark.parametrize("seed", [0, 1, 2, 3])
def test_the_expert_through_the_class_ends_like_the_wrapper_rollout(seed: int) -> None:
    knobs, horizon = STAGES["tiny"]
    env = HorizonEnv("rental", horizon=horizon, session_len=horizon, variants=VARIANTS, terminal="cup")
    ref = rollout(env, get_family("rental").policies["careful"](expert_spec(seed)), seed,
                  options={"difficulty": dict(knobs), "horizon": horizon, "session_len": horizon})
    ep = expert_episode(seed)
    assert math.isclose(ep["reward"], ref["return"], abs_tol=1e-9)
    assert ep["summary"]["success"] == bool(ref["verdict"]["success"]) is True
    assert ep["summary"]["ended_by"] == "finish"
    calls = [t for t in ep["turns"] if t["role"] == "assistant" and t.get("tool_calls")]
    assert len(calls) == ep["summary"]["calls"]
    assert ep["turns"][-1] == {"role": "assistant", "content": ep["turns"][-1]["content"]}  # a plain closing reply


def test_a_tool_result_carries_the_step_and_the_result() -> None:
    env = RentalShift()
    env.reset(seed=5)
    out = env.list_tickets()
    head = json.loads(out.split("\n")[0])
    assert head["step"] == 0 and isinstance(head["result"], dict | list)


def test_bad_arguments_still_cost_a_step() -> None:
    env = RentalShift()
    env.reset(seed=5)
    out = env.get_room(no_such_argument=1)
    assert env.env.env.step == 1 and env.calls == ["get_room"]
    assert "error" in out.lower() or "invalid" in out.lower()


def test_stopping_early_lets_the_shift_run_out_and_scores_it() -> None:
    env = RentalShift()
    env.reset(seed=7)
    env.list_tickets()
    reward = env.get_reward()
    assert env.over and env.ended_by == "stopped"
    assert env.summary is not None and env.summary["tickets_cup"] == 0
    assert reward == env.get_reward()  # scored once


def test_calls_after_the_end_are_refused_without_a_step() -> None:
    ep = RentalShift()
    ep.reset(seed=3)
    while not ep.over:
        ep.list_tickets()
    calls = len(ep.calls)
    assert OVER in ep.list_tickets()
    assert len(ep.calls) == calls


def test_prompt_is_the_same_for_every_seed_and_eval_seeds_are_refused() -> None:
    assert prompt_messages(0) == prompt_messages(123)
    assert eval_seed(4) & EVAL_BIT
    with pytest.raises(ValueError):
        expert_episode(eval_seed(0))


def test_episode_log(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    path = tmp_path / "episodes.jsonl"
    monkeypatch.setenv("HB_RL_EPISODE_LOG", str(path))
    expert_episode(11)
    row = json.loads(path.read_text().splitlines()[0])
    assert row["seed"] == 11 and row["success"] is True and row["tools"]["finish"] == 1
