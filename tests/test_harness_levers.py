"""Two harness levers aimed at what DeepSeek Flash does on the reactor: several tool calls per reply (each one a
step, chosen before seeing the others' results) and runs that end without a report."""

from __future__ import annotations

from typing import Any

import httpx

from conftest import make_spec, run
from horizon_bench.agents.llm import LLMAgent, LLMConfig
from horizon_bench.events import rebuild
from horizon_bench.family import get_family
from horizon_bench.tools import DEADLINE_STEPS_LEFT, FORCE_FINISH_STEPS_LEFT
from test_compaction import assert_valid_sequence
from test_llm_agent import FakeServer, call, completion
from test_todo import Recorder


def three_reads(body: dict[str, Any], n: int) -> dict[str, Any]:
    k = sum(1 for m in body["messages"] if m["role"] == "tool")
    return completion(call("read_sensor", {"name": "temp"}, cid=f"a{k}"), call("get_alarms", {}, cid=f"b{k}"),
                      call("read_sensor", {"name": "pressure"}, cid=f"c{k}"))


def test_one_call_per_reply_answers_the_rest_as_not_run_and_spends_no_step_on_them() -> None:
    spec = make_spec("llm", horizon=12, llm=LLMConfig(model="fake", calls_per_reply=1).to_dict())
    server = FakeServer(three_reads)
    _, store = run(spec, LLMAgent(spec, get_family("reactor"), transport=httpx.MockTransport(server)))
    records = store.records(spec.run_id)
    assert all(r["llm_call"] and r["tool"] == "read_sensor" and r["calls_skipped"] == 2 for r in records)
    assert len(server.requests) == 12  # one model call per step: every decision sees the result before it
    last = server.requests[-1]["messages"]
    assert_valid_sequence(last)
    skipped = [m for m in last if m["role"] == "tool" and "NOT RUN" in m["content"]]
    assert len(skipped) == 2 * 11 and all(m["tool_call_id"][0] in "bc" for m in skipped)
    assert all(r.ok for r in rebuild(store.events(spec.run_id)))


def test_without_the_limit_every_call_runs_one_per_step() -> None:
    spec = make_spec("llm", horizon=12, llm=LLMConfig(model="fake").to_dict())
    server = FakeServer(three_reads)
    _, store = run(spec, LLMAgent(spec, get_family("reactor"), transport=httpx.MockTransport(server)))
    assert len(server.requests) == 4 and "calls_skipped" not in store.records(spec.run_id)[0]


def test_deadline_notice_comes_once_with_the_steps_left() -> None:
    h = 20
    on = Recorder([("read_sensor", {"name": "temp"})])
    run(make_spec("llm", horizon=h, variants=["deadline"]), on)
    seen = {t: w for t, o in on.seen.items() for w in o.warnings if w.startswith("DEADLINE")}
    assert list(seen) == [h - DEADLINE_STEPS_LEFT] and f"{DEADLINE_STEPS_LEFT} steps are left" in seen[h - 5]
    off = Recorder([("read_sensor", {"name": "temp"})])
    run(make_spec("llm", horizon=h), off)
    assert not any(w.startswith("DEADLINE") for o in off.seen.values() for w in o.warnings)
    assert "deadline" in get_family("reactor").variants and "deadline" in get_family("annual_handoff").variants


# ---- force_finish (T17 round five) ---------------------------------------------------------------------------
def test_force_finish_fixes_tool_choice_to_finish_at_the_end_and_answers_queued_calls() -> None:
    def reply(body: dict[str, Any], n: int) -> dict[str, Any]:
        if isinstance(body.get("tool_choice"), dict):
            return completion(call("finish", {"report": {"events": [], "status": "normal"}}, cid=f"f{n}"))
        return completion(call("read_sensor", {"name": "temp"}, cid=f"a{n}"),
                          call("read_sensor", {"name": "pressure"}, cid=f"b{n}"),
                          call("set_coolant", {"pct": 50}, cid=f"c{n}"))

    h = 10
    spec = make_spec("llm", horizon=h, variants=["force_finish"], llm=LLMConfig(model="fake-model").to_dict(),
                     prices={"fake-model": [1.0, 2.0]})
    server = FakeServer(reply)
    v, store = run(spec, LLMAgent(spec, get_family("reactor"), transport=httpx.MockTransport(server)))
    assert v["end_reason"] == "finished" and v["finish_step"] == h - 1 - FORCE_FINISH_STEPS_LEFT
    forced = [b for b in server.requests if isinstance(b.get("tool_choice"), dict)]
    assert len(forced) == 1 and forced[0]["tool_choice"]["function"]["name"] == "finish"
    msgs = forced[0]["messages"]
    assert "Only finish is accepted" in msgs[-1]["content"]
    assert sum("only finish is accepted now" in str(m.get("content")) for m in msgs if m["role"] == "tool") >= 1
    assert all(r.ok for r in rebuild(store.events(spec.run_id)))
    # off: the same model never finishes
    plain = make_spec("llm", horizon=h, llm=LLMConfig(model="fake-model").to_dict(), prices={"fake-model": [1.0, 2.0]})
    v2, _ = run(plain, LLMAgent(plain, get_family("reactor"), transport=httpx.MockTransport(FakeServer(reply))))
    assert v2["end_reason"] == "horizon"
