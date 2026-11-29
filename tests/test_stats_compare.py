"""Paired statistics, the compare command, DeepSeek usage fields, cache-hit pricing and the thinking switch."""

from __future__ import annotations

import json
from typing import Any

import httpx

from conftest import make_spec, run
from horizon_bench.agents.llm import LLMAgent, LLMConfig
from horizon_bench.compare import compare
from horizon_bench.family import get_family
from horizon_bench.prefix_cache import reported_cached_tokens
from horizon_bench.stats import n_per_arm, paired_binary, paired_bootstrap, wilson
from horizon_bench.store import Store
from horizon_bench.telemetry import cost_usd
from test_llm_agent import FakeServer, call, completion


def test_wilson_stays_inside_zero_one_and_matches_known_values() -> None:
    lo, hi = wilson(0, 10)
    assert lo == 0.0 and abs(hi - 0.2775) < 1e-3
    lo, hi = wilson(7, 10)
    assert abs(lo - 0.3968) < 1e-3 and abs(hi - 0.8922) < 1e-3
    assert wilson(10, 10)[1] == 1.0


def test_mcnemar_uses_only_discordant_seeds() -> None:
    base = {i: i < 4 for i in range(10)}  # seeds 0-3 pass
    arm = {i: i in (0, 1, 2, 3, 5, 7, 8) for i in range(10)}  # keeps 0-3 and fixes 5, 7, 8
    pb = paired_binary(base, arm)
    assert (pb.both, pb.base_only, pb.arm_only, pb.neither) == (4, 0, 3, 3)
    assert pb.net == 3
    assert abs(pb.mcnemar_p - 0.25) < 1e-9  # 3 of 3 discordant one way: 2 * 0.5**3
    assert paired_binary({0: True}, {0: True}).mcnemar_p == 1.0


def test_paired_bootstrap_is_deterministic_and_brackets_the_mean() -> None:
    base = {i: float(i) for i in range(20)}
    arm = {i: float(i) + 0.5 for i in range(20)}
    diff, lo, hi = paired_bootstrap(base, arm, resamples=2000)
    assert diff == 0.5 and lo == 0.5 and hi == 0.5  # a constant shift has no spread
    noisy = {i: base[i] + (1.0 if i % 2 else -0.5) for i in range(20)}
    a = paired_bootstrap(base, noisy, resamples=2000, seed=3)
    assert a == paired_bootstrap(base, noisy, resamples=2000, seed=3)
    assert a[1] <= a[0] <= a[2]


def test_n_per_arm_known_value() -> None:
    assert n_per_arm(0.4, 0.7) == 42


def test_compare_pairs_runs_by_seed_and_reports_both_kinds_of_metric() -> None:
    store = Store(":memory:")
    for seed in range(3):
        run(make_spec("pid", horizon=30, seed=seed, batch="base"), store=store)
        run(make_spec("pid", horizon=30, seed=seed, batch="arm"), store=store)
    text = compare(store, "base", ["arm"], resamples=500)
    assert "## arm (3 paired runs)" in text
    assert "| success |" in text and "| control_kept |" in text and "| time_in_band |" in text
    # identical policy and seeds: nothing is fixed or broken and the difference is exactly zero
    assert "| 0 | 0 | 1.000 | cannot tell at this n |" in text
    assert "+0 [+0, +0]" in text


def test_deepseek_cache_fields_and_cache_hit_price() -> None:
    usage = {"prompt_tokens": 1000, "completion_tokens": 10, "prompt_cache_hit_tokens": 800,
             "prompt_cache_miss_tokens": 200}
    assert reported_cached_tokens(usage) == 800
    prices = {"m": [0.30, 0.60, 0.03]}
    assert abs(cost_usd("m", 1000, 10, prices, 800) - (800 * 0.03 + 200 * 0.30 + 10 * 0.60) / 1e6) < 1e-12
    assert abs(cost_usd("m", 1000, 10, {"m": [0.30, 0.60]}, 800) - (1000 * 0.30 + 10 * 0.60) / 1e6) < 1e-12


def test_thinking_switch_is_sent_and_reasoning_content_is_sent_back() -> None:
    def reply(body: dict[str, Any], n: int) -> dict[str, Any]:
        out = completion(call("read_sensor", {"name": "temp"}, cid=f"c{n}"))
        out["choices"][0]["message"]["reasoning_content"] = f"thought {n}"
        out["usage"]["prompt_cache_hit_tokens"] = 60
        out["usage"]["completion_tokens_details"] = {"reasoning_tokens": 0 if n == 2 else 7}
        return out

    spec = make_spec("llm", horizon=4, llm=LLMConfig(model="ds", thinking="disabled", reasoning_effort="high")
                     .to_dict(), prices={"ds": [1.0, 2.0, 0.1]})
    server = FakeServer(reply)
    _, store = run(spec, LLMAgent(spec, get_family("reactor"), transport=httpx.MockTransport(server)))
    first, second = server.requests[0], server.requests[1]
    assert first["thinking"] == {"type": "disabled"} and first["reasoning_effort"] == "high"
    earlier = [m for m in second["messages"] if m["role"] == "assistant"]
    assert earlier and earlier[0]["reasoning_content"] == "thought 1"
    recs = [r for r in store.records(spec.run_id) if r["llm_call"]]
    assert recs[0]["cached_tokens"] == 60 and recs[0]["reasoning_chars"] == len("thought 1")
    # thinking on still lets a call spend no reasoning tokens; the reported count is kept per call, 0 included
    assert [r["reasoning_tokens"] for r in recs[:2]] == [7, 0]
    assert abs(recs[0]["cost_usd"] - (60 * 0.1 + 40 * 1.0 + 20 * 2.0) / 1e6) < 1e-12


def test_defaults_keep_the_stored_spec_unchanged() -> None:
    stored = LLMConfig().to_dict()
    for key in ("thinking", "reasoning_effort", "tool_observation", "submission"):
        assert key not in stored
    assert json.loads(json.dumps(stored)) == stored


def test_compare_can_keep_a_range_of_seed_indices() -> None:
    store = Store(":memory:")
    for seed in range(4):
        run(make_spec("pid", horizon=30, seed=seed, batch="base"), store=store)
        run(make_spec("pid", horizon=30, seed=seed, batch="arm"), store=store)
    text = compare(store, "base", ["arm"], resamples=200, seeds=(2, 4))
    assert "## arm (2 paired runs)" in text and "seed indices 2-3" in text
