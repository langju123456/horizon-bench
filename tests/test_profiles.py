"""T11 profiles: merge rules, resolution order, lint, change kinds, the five middleware, aliases, resume."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import httpx
import pytest

from conftest import make_spec, run
from horizon_bench.agents.llm import PRE_FINISH_CHECK, PRE_FINISH_REVIEW, REFLECTION, LLMAgent, LLMConfig
from horizon_bench.family import get_family
from horizon_bench.profiles import HarnessProfile, classify_changes, lint, merge, profile_sha, resolve
from horizon_bench.runner import Runner, SimulatedCrash
from horizon_bench.store import Store
from test_llm_agent import FakeServer, call, completion

HB = [sys.executable, "-c", "import sys; from horizon_bench.cli import main; sys.exit(main())"]


def P(**kw: Any) -> HarnessProfile:
    return HarnessProfile.model_validate(kw)


def test_three_merge_rules() -> None:
    a = P(system_prompt_suffix="a", reasoning={"normal": "off"}, extra_middleware=["loop_detection"],
          sampling={"temperature": 0.2}, tool_call={"retry_on_schema_error": 1})
    b = P(reasoning={"final_report": "on"}, extra_middleware=["pre_finish_check"],
          excluded_middleware=["loop_detection"], sampling={"top_p": 0.9})
    m = merge(a, b)
    assert m.system_prompt_suffix == "a"  # scalar: None leaves the earlier value
    assert merge(m, P(system_prompt_suffix="b")).system_prompt_suffix == "b"  # a set value wins
    assert m.reasoning == {"normal": "off", "final_report": "on"}  # dicts merge key by key
    assert m.sampling.temperature == 0.2 and m.sampling.top_p == 0.9 and m.tool_call.retry_on_schema_error == 1
    assert m.middleware() == ["pre_finish_check"]  # lists union; an exclusion anywhere wins


def test_resolution_order_and_hash(tmp_path: Path) -> None:
    (tmp_path / "deepseek.json").write_text(json.dumps({"extra_middleware": ["schema_error_feedback"],
                                                        "system_prompt_suffix": "provider"}))
    (tmp_path / "deepseek__flash.json").write_text(json.dumps({"system_prompt_suffix": "model"}))
    prof, used = resolve("deepseek:flash", tmp_path)
    assert prof.system_prompt_suffix == "model" and prof.middleware() == ["schema_error_feedback"]
    assert [Path(u).name for u in used] == ["deepseek.json", "deepseek__flash.json"]
    assert profile_sha(prof) == profile_sha(HarnessProfile.model_validate(prof.model_dump()))
    assert resolve("deepseek:other", tmp_path)[0].system_prompt_suffix == "provider"


def test_lint_rejects_case_specific_numbers_and_changes_are_classified() -> None:
    assert lint(P(system_prompt_suffix="keep it near 180 degC"))
    assert lint(P(tool_description_overrides={"read_sensor": "check seed 7"}))
    assert not lint(P(system_prompt_suffix="Read the temperature before every valve move."))
    kinds = classify_changes(P(system_prompt_suffix="x", extra_middleware=["loop_detection"],
                               tool_call={"parallel": False}))
    assert kinds == {"mechanical": ["middleware.loop_detection", "tool_call.parallel"],
                     "domain": ["system_prompt_suffix"]}


def test_the_repo_profiles_pass_lint() -> None:
    for key in ("deepseek:deepseek-flash", "ollama:hb-qwen3-8b"):
        prof, used = resolve(key)
        assert used and not lint(prof)


def agent_run(profile: HarnessProfile, reply: Any, horizon: int = 20, **kw: Any) -> tuple[Any, Store, FakeServer]:
    spec = make_spec("llm", horizon=horizon, llm=LLMConfig(model="fake", profile=profile.model_dump(),
                                                           profile_sha=profile_sha(profile)).to_dict(), **kw)
    server = FakeServer(reply)
    verdict, store = run(spec, LLMAgent(spec, get_family("reactor"), transport=httpx.MockTransport(server)))
    return verdict, store, server


def reads(body: dict[str, Any], n: int = 0) -> dict[str, Any]:
    k = sum(1 for m in body["messages"] if m["role"] == "tool")
    return completion(call("read_sensor", {"name": "temp"}, cid=f"r{k}"))


def last_text(server: FakeServer) -> str:
    return json.dumps(server.requests[-1]["messages"])


def test_reflection_and_step_budget_notices() -> None:
    _, _, server = agent_run(P(extra_middleware=["tool_result_reflection", "step_budget_notice"]), reads)
    assert REFLECTION in server.requests[0]["messages"][0]["content"]
    assert last_text(server).count("STEP BUDGET") == 2  # at 20 % and at 10 % of the steps left, once each


def test_schema_error_feedback_sends_the_schema_a_limited_number_of_times() -> None:
    def bad(body: dict[str, Any], n: int = 0) -> dict[str, Any]:
        k = sum(1 for m in body["messages"] if m["role"] == "tool")
        return completion(call("set_coolant", {"pct": "lots"}, cid=f"b{k}"))

    _, _, server = agent_run(P(extra_middleware=["schema_error_feedback"],
                               tool_call={"retry_on_schema_error": 2}), bad, horizon=6)
    assert last_text(server).count("SCHEMA for set_coolant") == 2


def test_loop_detection_and_tool_aliases() -> None:
    _, store, server = agent_run(P(extra_middleware=["loop_detection"], tool_aliases={"read_sensor": "sensor"}),
                                 lambda body, n: completion(call("sensor", {"name": "temp"}, cid=f"x{n}")), horizon=6)
    names = {t["function"]["name"] for t in server.requests[0]["tools"]}
    assert "sensor" in names and "read_sensor" not in names
    spec = make_spec("llm", horizon=6)
    assert all(r["tool"] == "read_sensor" and not r["flags"]["invalid_args"] for r in store.records(spec.run_id))
    assert "REPEAT: you made the same call (read_sensor)" in last_text(server)


def test_pre_finish_check_answers_the_first_finish_then_lets_it_through() -> None:
    report = {"report": {"events": [], "status": "normal", "summary": "quiet shift"}}

    def finisher(body: dict[str, Any], n: int = 0) -> dict[str, Any]:
        return completion(call("finish", report, cid=f"f{n}"))

    verdict, _, server = agent_run(P(extra_middleware=["pre_finish_check"]), finisher, horizon=10)
    assert PRE_FINISH_CHECK in json.dumps(server.requests[1]["messages"])
    assert verdict["end_reason"] == "finished" and verdict["finish_step"] == 1  # the check took one step


def test_pre_finish_review_takes_one_step_and_only_when_the_second_finish_fits() -> None:
    report = {"report": {"events": [], "status": "normal", "summary": "quiet shift"}}

    def finish_from(first: int) -> Any:
        def reply(body: dict[str, Any], n: int = 0) -> dict[str, Any]:
            k = sum(1 for m in body["messages"] if m["role"] == "tool")
            if k < first:
                return completion(call("read_sensor", {"name": "temp"}, cid=f"r{k}"))
            return completion(call("finish", report, cid=f"f{k}"))
        return reply

    verdict, _, server = agent_run(P(extra_middleware=["pre_finish_review"]), finish_from(3), horizon=10)
    assert PRE_FINISH_REVIEW.format(left=6) in json.dumps(server.requests[4]["messages"])  # first finish at step 3
    assert verdict["finish_step"] == 4  # the review took one step, then the second finish went through
    # first finish at the last step (9): no room for a second one, so it is not held back
    verdict, _, server = agent_run(P(extra_middleware=["pre_finish_review"]), finish_from(9), horizon=10)
    assert verdict["finish_step"] == 9 and "pre-finish review" not in json.dumps(server.requests[-1]["messages"])
    # the old check holds the last-step finish back and the run ends unfinished: the T11 failure
    verdict, _, _ = agent_run(P(extra_middleware=["pre_finish_check"]), finish_from(9), horizon=10)
    assert verdict["end_reason"] == "horizon" and verdict["finish_step"] is None


def test_middleware_state_survives_a_crash() -> None:
    prof = P(extra_middleware=["loop_detection", "step_budget_notice"])
    spec = make_spec("llm", horizon=20, llm=LLMConfig(model="fake", profile=prof.model_dump()).to_dict())

    def agent() -> LLMAgent:
        return LLMAgent(spec, get_family("reactor"), transport=httpx.MockTransport(FakeServer(reads)))

    whole = Store(":memory:")
    Runner(whole, runs_dir=None).start(spec, agent())
    crashed = Store(":memory:")
    with pytest.raises(SimulatedCrash):
        Runner(crashed, runs_dir=None).start(spec, agent(), crash_after=16)
    Runner(crashed, runs_dir=None).resume(spec.run_id, agent())
    assert crashed.events(spec.run_id) == whole.events(spec.run_id)


def test_cli_show_and_run_refuse_a_profile_that_fails_lint(tmp_path: Path) -> None:
    (tmp_path / "x.json").write_text(json.dumps({"system_prompt_suffix": "hold 180"}))
    shown = subprocess.run([*HB, "profile", "x", "--profile-dir", str(tmp_path)], capture_output=True, text=True)
    assert shown.returncode == 1 and json.loads(shown.stdout)["lint"]
    ran = subprocess.run([*HB, "--runs-dir", str(tmp_path), "run", "--policy", "llm", "--model", "m", "--horizon",
                          "5", "--profile", "x", "--profile-dir", str(tmp_path)], capture_output=True, text=True)
    assert ran.returncode != 0 and "profile rejected by lint" in ran.stderr
