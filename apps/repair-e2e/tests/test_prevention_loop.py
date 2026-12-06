"""Injection tests for the loop / retry-storm guard: a scripted model that repeats the same call without end.

Without the guard the request runs to the model-turn limit and runs the call every time; with it the third identical
call is not run, the model is corrected once, and a repeat after that ends the request as ``loop_detected``.
The scripted model also reports token usage, so the token budget can be tested without a real model.
"""

import json

import httpx
import pytest
from repair_e2e import config, guards
from repair_e2e.agent import Agent

USAGE = {"prompt_tokens": 3000, "completion_tokens": 100}


def call(name, args, n):
    return {"role": "assistant", "content": "", "tool_calls": [
        {"id": f"c{n}", "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}]}


@pytest.fixture()
def rig(tmp_path):
    """An agent whose business system counts the calls it receives and whose model is a plain function."""
    seen = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req.url.path)
        if req.url.path.endswith("/open-items"):
            return httpx.Response(200, json={"work_orders": [], "approvals": [], "as_of": "now"})
        return httpx.Response(200, json={"id": "U-1", "name": "王先生", "room_id": "R-1"})

    a = Agent(tmp_path)
    a.backend.http = httpx.Client(base_url="http://backend", transport=httpx.MockTransport(handler))
    a.seen, a.model_calls = seen, []
    return a


def script(agent, monkeypatch, make):
    def chat(msgs, tools):
        n = sum(1 for m in msgs if m.get("role") == "assistant") + 1
        agent.model_calls.append(n)
        return make(n, msgs), dict(USAGE)
    monkeypatch.setattr(agent.model, "chat", chat)


def same_call(n, msgs):
    return call("get_my_open_items", {}, n)


def tool_texts(agent, tid):
    return [s for s in agent.traces.steps(tid) if s["kind"] == "tool"]


def test_without_the_guard_the_loop_runs_to_the_turn_limit(rig, monkeypatch):
    monkeypatch.setattr(config, "LOOP_GUARD", False)
    monkeypatch.setattr(config, "MAX_REQUEST_TOKENS", 0)
    script(rig, monkeypatch, same_call)
    out = rig.start("U-1", "厨房下水堵了")
    executed = [p for p in rig.seen if p.endswith("/open-items")]
    # one read at the start of the turn for the context, then one per model call
    assert out["status"] == "stopped" and len(rig.model_calls) == config.MAX_MODEL_TURNS
    assert len(executed) - 1 == config.MAX_MODEL_TURNS - 1


def test_with_the_guard_the_third_identical_call_is_corrected_and_the_fourth_ends_it(rig, monkeypatch):
    monkeypatch.setattr(config, "MAX_REQUEST_TOKENS", 0)
    script(rig, monkeypatch, same_call)
    out = rig.start("U-1", "厨房下水堵了")
    assert out["status"] == "loop_detected" and out["reply"] == guards.HALT_REPLY["loop_detected"]
    assert len(rig.model_calls) == 4  # calls 1-2 run, 3 is corrected, 4 ends the request
    executed = [p for p in rig.seen if p.endswith("/open-items")]
    assert len(executed) - 1 == 2
    tools = tool_texts(rig, out["thread_id"])
    assert "repeated_call" in json.dumps(tools[2]["data"])
    names = [s["name"] for s in rig.traces.steps(out["thread_id"]) if s["kind"] == "harness"]
    assert "loop_warning" in names and "loop_detected" in names and "guards" in names
    assert rig.traces.thread(out["thread_id"])["status"] == "loop_detected"


def test_a_model_that_changes_course_after_the_correction_finishes(rig, monkeypatch):
    def make(n, msgs):
        if n <= 3:
            return call("get_my_open_items", {}, n)
        return {"role": "assistant", "content": "您当前没有未完成的工单。"}
    script(rig, monkeypatch, make)
    out = rig.start("U-1", "我的工单")
    assert out["status"] == "done" and "没有未完成" in out["reply"]


def test_the_same_call_four_times_in_a_window_is_caught_even_when_interleaved(rig, monkeypatch):
    cycle = [("get_tenant", {}), ("get_my_open_items", {})]

    def make(n, msgs):
        name, args = cycle[n % 2]
        return call(name, args, n)
    monkeypatch.setattr(config, "MAX_REQUEST_TOKENS", 0)
    script(rig, monkeypatch, make)
    out = rig.start("U-1", "我的工单")
    assert out["status"] == "loop_detected" and len(rig.model_calls) < config.MAX_MODEL_TURNS


def test_token_budget_ends_a_request_with_changing_calls(rig, monkeypatch):
    monkeypatch.setattr(config, "MAX_REQUEST_TOKENS", 10_000)  # 3,100 a call: the fourth call crosses it

    def make(n, msgs):
        return call("get_my_open_items", {"n": n}, n)  # different arguments every time: no loop, only cost
    script(rig, monkeypatch, make)
    out = rig.start("U-1", "我的工单")
    assert out["status"] == "budget_exceeded" and len(rig.model_calls) == 4
    # one read for the context, three calls that ran; the fourth reply crossed the budget and its call never ran
    assert len([p for p in rig.seen if p.endswith("/open-items")]) == 1 + 3


def test_time_budget_counts_model_and_tool_time(rig, monkeypatch):
    monkeypatch.setattr(config, "MAX_REQUEST_ACTIVE_S", 0.5)
    monkeypatch.setattr(config, "MAX_REQUEST_TOKENS", 0)
    import time

    def make(n, msgs):
        time.sleep(0.3)
        return call("get_my_open_items", {"n": n}, n)
    script(rig, monkeypatch, make)
    out = rig.start("U-1", "我的工单")
    assert out["status"] == "budget_exceeded" and len(rig.model_calls) == 2


def test_check_loop_unit():
    k = guards.call_key("a", {"x": 1})
    recent, verdicts = [], []
    for _ in range(3):
        verdict, recent = guards.check_loop(recent, k, warned=False)
        verdicts.append(verdict)
    assert verdicts == ["ok", "ok", "warn"]
    assert guards.check_loop(recent, k, warned=True)[0] == "halt"
    # the same arguments in another key order are the same call; different arguments are not
    assert guards.call_key("a", {"x": 1, "y": 2}) == guards.call_key("a", {"y": 2, "x": 1})
    assert guards.check_loop(recent, guards.call_key("a", {"x": 2}), warned=False)[0] == "ok"
