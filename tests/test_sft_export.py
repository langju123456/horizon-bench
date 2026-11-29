"""SFT export: the agent's own view of an expert shift, recovery demonstrations, and no eval seed."""

from __future__ import annotations

import json
import random

import pytest

from horizon_bench.sft_export import EVAL_BIT, MISTAKES, export_run

REFUSALS = ("DENIED", "NEEDS APPROVAL", "no such record")


def _check_format(conv: dict) -> None:
    msgs, tools = conv["messages"], conv["tools"]
    names = {t["function"]["name"] for t in tools}
    assert msgs[0]["role"] == "system" and msgs[1]["role"] == "user"
    open_ids: list[str] = []
    for m in msgs[1:]:
        if m["role"] == "assistant":
            assert not open_ids, "every tool call is answered before the next assistant turn"
            for call in m["tool_calls"]:
                assert call["function"]["name"] in names
                json.loads(call["function"]["arguments"])
                open_ids.append(call["id"])
        elif m["role"] == "tool":
            assert m["tool_call_id"] == open_ids.pop(0)
    assert msgs[-1]["role"] == "assistant"


def test_an_expert_shift_is_exported_as_the_agent_sees_it_and_mostly_still_passes() -> None:
    runs = [export_run("rental", s) for s in range(100, 112)]
    passed = [r for r in runs if r["success"]]
    # the agent's own context trims take steps, and a few experts then finish across the session boundary
    assert len(passed) >= 9 and not any(r["mismatches"] for r in runs)
    for r in passed:
        for conv in r["conversations"]:
            _check_format(conv)
    first = passed[0]["conversations"][0]["messages"]
    assert "租赁 SaaS 平台" in first[0]["content"] and "Session 1" in first[1]["content"]


def test_the_reactor_reference_exports_too() -> None:
    r = export_run("reactor", 101, variants=())
    assert r["success"] and not r["mismatches"]
    for conv in r["conversations"]:
        _check_format(conv)


def test_no_eval_seed_can_be_exported() -> None:
    with pytest.raises(ValueError):
        export_run("rental", EVAL_BIT | 5)
    assert all(not (export_run("rental", s)["seed"] & EVAL_BIT) for s in (102, 103))
    assert export_run("rental", 102)["split"] == "dev"


@pytest.mark.parametrize("kind", MISTAKES)
def test_recovery_demonstrations_show_the_refusal_and_still_pass_the_judge(kind: str) -> None:
    for seed in range(100, 140):
        r = export_run("rental", seed, mistake=kind, after_step=3)
        if r["injected"] and r["success"]:
            break
    else:
        pytest.fail(f"no passing recovery demonstration for {kind}")
    msgs = [m for c in r["conversations"] for m in c["messages"]]
    i = next(i for i, m in enumerate(msgs) if m.get("weight") == 0)
    assert msgs[i]["role"] == "assistant" and msgs[i + 1]["role"] == "tool"
    assert any(word in msgs[i + 1]["content"] for word in REFUSALS)
    assert sum(1 for m in msgs if m.get("weight") == 0) == 1


def test_turn_examples_never_target_a_mistake() -> None:
    import importlib.util
    import pathlib

    path = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "export_sft.py"
    spec = importlib.util.spec_from_file_location("export_sft", path)
    mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    r = export_run("rental", 105, mistake="direct_refund", after_step=3)
    assert r["injected"]
    for conv in r["conversations"]:
        for ex in mod.turn_examples(conv, 4, random.Random(0)):
            assert ex["messages"][-1]["role"] == "assistant"
            assert all("weight" not in m for m in ex["messages"])
            assert ex["messages"][-1]["tool_calls"][0]["function"]["name"] != "refund_deposit"
