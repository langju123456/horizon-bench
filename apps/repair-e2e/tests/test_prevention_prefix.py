"""Injection tests for the prefix guard: put a timestamp in the system prompt, shuffle the tool list, and the guard
reports it; the shipped code keeps one prefix per request kind however TOOLS_BY_KIND is written.

Why it matters (recorded probe, docs/findings.md T1, DeepSeek): a time line at the top of the system prompt takes the
cache-hit share from 0.93 to 0.03; reordering the tool list on every call costs +326 %.
"""

import json
import random

import httpx
import pytest
from repair_e2e import agent as agent_mod
from repair_e2e import config, guards
from repair_e2e.agent import Agent


def call(name, n):
    return {"role": "assistant", "content": "", "tool_calls": [
        {"id": f"c{n}", "type": "function", "function": {"name": name, "arguments": "{}"}}]}


@pytest.fixture()
def rig(tmp_path, monkeypatch):
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path.endswith("/open-items"):
            return httpx.Response(200, json={"work_orders": [], "approvals": [], "as_of": "now"})
        return httpx.Response(200, json={"id": "U-1", "name": "王先生", "room_id": "R-1"})

    a = Agent(tmp_path)
    a.backend.http = httpx.Client(base_url="http://backend", transport=httpx.MockTransport(handler))
    a.prefixes = []  # (system text, tool names, digest) as each model call received them

    def chat(msgs, tools):
        n = sum(1 for m in msgs if m.get("role") == "assistant") + 1
        a.prefixes.append(guards.prefix_digest(msgs[0]["content"], tools))
        a.tool_orders = [t["function"]["name"] for t in tools]
        steps = ["get_tenant", "get_my_open_items", "get_contract", "get_repair_catalog"]
        return (call(steps[n - 1], n) if n <= len(steps) else {"role": "assistant", "content": "好的"}), {}
    monkeypatch.setattr(a.model, "chat", chat)
    return a


def test_clean_prefix_is_one_digest_and_no_violation(rig):
    rig.start("U-1", "厨房下水堵了")
    rig.start("U-2", "水管漏水")
    assert len(rig.prefixes) == 10 and len(set(rig.prefixes)) == 1
    assert not [k for k in rig.metrics if k.startswith("prefix_guard.")]
    assert rig.tool_orders == sorted(rig.tool_orders)


def test_timestamp_in_the_system_prompt_is_reported_on_every_call(rig, monkeypatch):
    clock = iter(range(10_000))

    def with_time(kind):
        return f"现在是 2026-12-06 10:{next(clock) % 60:02d}:11。\n" + agent_mod.COMMON
    monkeypatch.setattr(agent_mod, "system_prompt", with_time)
    out = rig.start("U-1", "厨房下水堵了")
    assert len(rig.prefixes) == 5 and len(set(rig.prefixes)) == 5  # no two calls share a prefix: no cache hit
    assert rig.metrics["prefix_guard.timestamp_in_system_prompt"] == 5
    assert rig.metrics["prefix_guard.prefix_changed_within_request"] == 4
    assert rig.metrics["prefix_guard.prefix_changed_across_requests"] == 4
    names = [s["name"] for s in rig.traces.steps(out["thread_id"]) if s["kind"] == "harness"]
    assert names.count("prefix_guard") == 5


def test_shuffled_tool_list_is_reported(rig, monkeypatch):
    rnd = random.Random(1)

    def shuffled(kind):
        tools = [agent_mod.TOOL_DEFS[n] for n in agent_mod.TOOLS_BY_KIND[kind]]
        rnd.shuffle(tools)
        return tools
    monkeypatch.setattr(agent_mod, "tools_for", shuffled)
    rig.start("U-1", "厨房下水堵了")
    assert len(set(rig.prefixes)) > 1
    assert rig.metrics["prefix_guard.tools_not_sorted"] >= 1
    assert rig.metrics["prefix_guard.prefix_changed_within_request"] >= 1


def test_shipped_tools_for_ignores_the_order_tools_are_listed_in(rig, monkeypatch):
    monkeypatch.setitem(agent_mod.TOOLS_BY_KIND, "repair", list(reversed(agent_mod.TOOLS_BY_KIND["repair"])))
    rig.start("U-1", "厨房下水堵了")
    assert len(set(rig.prefixes)) == 1 and rig.tool_orders == sorted(rig.tool_orders)
    assert not [k for k in rig.metrics if k.startswith("prefix_guard.")]


def test_guard_off_reports_nothing(rig, monkeypatch):
    monkeypatch.setattr(config, "PREFIX_GUARD", False)
    monkeypatch.setattr(agent_mod, "system_prompt", lambda kind: "2026-12-06 10:00:00\n" + agent_mod.COMMON)
    rig.start("U-1", "厨房下水堵了")
    assert not rig.metrics


def test_the_shipped_prompts_have_no_timestamp_and_the_regex_catches_the_usual_forms():
    for kind in agent_mod.TOOLS_BY_KIND:
        assert not guards.prefix_violations(agent_mod.system_prompt(kind), agent_mod.tools_for(kind)), kind
    for bad in ("2026-12-06T10:00:00Z", "2026-12-06 10:00", "now 10:00:11", "ts=1765000000", "ts=1765000000123"):
        assert guards.TIMESTAMP.search(bad), bad
    assert not guards.TIMESTAMP.search("超过 500 元；每月 5 号；R-A1201；4100 元/月")
    json.dumps(guards.prefix_bytes("x", []).decode())
