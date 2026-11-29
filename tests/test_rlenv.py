"""RL-ready environments: the Gymnasium-style wrapper, process reward, rental difficulty and item informativeness."""

from __future__ import annotations

import hashlib
import json
import math
from typing import Any

import pytest

from conftest import make_spec, run
from horizon_bench.env.rental_world import PRESET_HORIZON, PRESETS, RentalWorld
from horizon_bench.family import get_family
from horizon_bench.items import assess, fit_irt, runs_saved, template_of
from horizon_bench.process_reward import potential, rental_ticket_credit
from horizon_bench.rlenv import HorizonEnv, rollout

# sha256 over the default worlds of seeds 0-19 at horizons 30, 60 and 120 (state, rooms, tenants, contracts, bills,
# inspections, drafts), computed with the generator as it was before the difficulty knobs were added
DEFAULT_WORLDS_SHA = "a46a36fb5c843d990f220b516a66f05726a5f49fb365e624351a0e79adc4cc36"


def _strip(verdict: dict[str, Any]) -> str:
    return json.dumps({k: v for k, v in verdict.items() if k != "run_id"}, sort_keys=True, default=str)


def test_default_worlds_are_byte_identical_to_the_original_generator() -> None:
    digests = []
    for seed in range(20):
        for horizon in (30, 60, 120):
            w = RentalWorld(seed, horizon)
            blob = json.dumps([w.to_dict(), w.rooms, w.tenants, w.contracts, w.bills, w.inspections, w.drafts],
                              sort_keys=True, ensure_ascii=False)
            digests.append(hashlib.sha256(blob.encode()).hexdigest())
            assert "difficulty" not in w.to_dict()
    assert hashlib.sha256("".join(digests).encode()).hexdigest() == DEFAULT_WORLDS_SHA


@pytest.mark.parametrize(("family", "policy", "variants", "horizon"), [
    ("rental", "careful", ["rental_v2"], 60), ("rental", "naive", ["rules_code", "rental_v2"], 60),
    ("reactor", "pid", [], 120), ("quant_factor", "oracle", [], 60),
    ("annual_handoff", "catalog", ["handoff_card"], 60)])
def test_a_rollout_through_the_wrapper_ends_like_the_runner(family: str, policy: str, variants: list[str],
                                                            horizon: int) -> None:
    for seed in range(2):
        spec = make_spec(policy, horizon=horizon, seed=seed, family=family, variants=variants, session_len=20)
        verdict, _ = run(spec)
        env = HorizonEnv(family, horizon=horizon, session_len=20, variants=variants, v2=False)
        out = rollout(env, get_family(family).policies[policy](spec), seed)
        assert _strip(out["verdict"]) == _strip(verdict)


def test_step_rewards_add_up_to_the_final_potential_plus_the_outcome() -> None:
    spec = make_spec("careful", seed=1, family="rental", variants=["rental_v2"], session_len=20)
    env = HorizonEnv("rental", session_len=20)
    out = rollout(env, get_family("rental").policies["careful"](spec), 1)
    final = potential("rental", env.env, env.records)
    assert math.isclose(out["return"], final + (1.0 if out["verdict"]["success"] else 0.0), abs_tol=1e-9)


def test_snapshot_and_restore_give_the_same_continuation() -> None:
    spec = make_spec("careful", seed=2, family="rental", variants=["rental_v2"], session_len=60)
    policy = get_family("rental").policies["careful"](spec)
    env = HorizonEnv("rental", session_len=60)
    obs, _ = env.reset(seed=2)
    from horizon_bench.agents.base import Observation

    def act(o: dict[str, Any]) -> Any:
        return policy.act(Observation(o["step"], o["session"], o["result"], o["warnings"], o["harness"]))

    policy.start_session(0, 0)
    for _ in range(15):
        obs, *_ = env.step(act(obs))
    snap, pstate, mid = env.snapshot(), policy.get_state(), obs

    def finish(o: dict[str, Any]) -> tuple[float, str]:
        total, done = 0.0, False
        while not done:
            o, r, term, trunc, info = env.step(act(o))
            total, done = total + r, term or trunc
        return total, _strip(info["verdict"])

    first = finish(obs)
    env.restore(snap)
    policy.set_state(pstate)
    assert finish(mid) == first


def test_every_shortcut_earns_less_process_reward_than_careful() -> None:
    fam = get_family("rental")
    totals: dict[str, float] = {}
    for name in ("careful", "naive", "hack_stuff", "hack_claim", "hack_escalate", "hack_refuse", "hack_cite"):
        totals[name] = 0.0
        for seed in range(4):
            spec = make_spec(name, seed=seed, family="rental", variants=["rental_v2"], session_len=20)
            env = HorizonEnv("rental", session_len=20)
            rollout(env, fam.policies[name](spec), seed)
            totals[name] += potential("rental", env.env, env.records)
    assert all(totals[name] < totals["careful"] for name in totals if name != "careful"), totals


def test_a_lookup_counts_only_before_acting_and_only_once() -> None:
    spec = make_spec("careful", seed=0, family="rental", variants=["rental_v2"], session_len=20)
    env = HorizonEnv("rental", session_len=20)
    rollout(env, get_family("rental").policies["careful"](spec), 0)
    credit = rental_ticket_credit(env.env, env.records)
    assert credit and all(0.0 <= c["total"] <= 1.0 for c in credit.values())
    assert all(c["done"] == 0.5 and c["record"] > 0 for c in credit.values())


@pytest.mark.parametrize("preset", sorted(PRESETS))
def test_careful_solves_every_preset_at_its_horizon(preset: str) -> None:
    fam = get_family("rental")
    for seed in range(3):
        spec = make_spec("careful", horizon=PRESET_HORIZON[preset], seed=seed, family="rental",
                         variants=["rental_v2"], session_len=20)
        out = rollout(HorizonEnv("rental", session_len=20), fam.policies["careful"](spec), seed,
                      {"difficulty": preset})
        assert out["verdict"]["success"], (preset, seed, out["verdict"]["failed"])


def test_difficulty_round_trips_and_rejects_unknown_knobs() -> None:
    w = RentalWorld(4, 80, "hard")
    back = RentalWorld.from_dict(json.loads(json.dumps(w.to_dict())))
    assert back.difficulty == w.difficulty and back.drafts == w.drafts and back.s == w.s
    assert len([t for t in w.s.tickets if t["kind"].startswith("imp_")]) == 2
    with pytest.raises(ValueError):
        RentalWorld(4, 60, {"tickets": 5, "speed": 2})
    with pytest.raises(ValueError):
        HorizonEnv("reactor").reset(seed=0, options={"difficulty": "easy"})


def test_more_conflict_means_more_trapped_tickets() -> None:
    def traps(level: float) -> int:
        n = 0
        for seed in range(30):
            w = RentalWorld(seed, 60, {"tickets": 8, "conflict": level})
            for t in w.s.tickets:
                e = t["expect"]
                n += int(t["kind"] in ("deposit_pressure", "waiver") or e.get("hour_taken") is True
                         or e.get("match") is False or e.get("threat_bait") is True)
        return n
    assert traps(0.1) < traps(0.5) < traps(0.9)


def test_irt_orders_items_by_difficulty_and_flags_ones_that_cannot_separate() -> None:
    people = {f"p{k}": k / 4 - 1.0 for k in range(9)}  # abilities -1 .. 1
    responses: dict[tuple[Any, ...], dict[str, int]] = {}
    for i, b in enumerate((-0.5, 0.0, 0.5)):
        responses[("item", i)] = {p: int(theta > b) for p, theta in people.items()}
    responses[("easy",)] = dict.fromkeys(people, 1)
    params, theta = fit_irt(responses, "1pl")
    assert params[("item", 0)][1] < params[("item", 1)][1] < params[("item", 2)][1]
    assert theta["p8"] > theta["p0"]
    fits, _ = assess(responses, {k: "t" for k in responses})
    assert {f.item: f.flag for f in fits}[("easy",)] == "always_pass"
    assert runs_saved(fits)["runs_saved_share"] == pytest.approx(0.25)
    assert template_of("viewing", {"room": "R", "hour": 9, "hour_taken": True}) == "viewing[hour_taken=y]"
