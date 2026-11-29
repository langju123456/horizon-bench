"""Code actions: the program runs step by step from recorded results, the sandbox refuses what it must, and an
agent in code mode spends one model call on several plant steps, resumably."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from conftest import make_spec, run
from horizon_bench.agents import codeact
from horizon_bench.agents.llm import LLMAgent, LLMConfig
from horizon_bench.family import get_family
from horizon_bench.runner import Runner, SimulatedCrash
from horizon_bench.store import Store
from test_llm_agent import FakeServer, call, completion, llm_run

PARAMS = {"read_sensor": ["name"], "set_coolant": ["pct"], "finish": ["report"]}
LOOP = "for i in range(3):\n    t = read_sensor('temp')\n    print(t['value'])\n"


def test_a_program_pauses_at_each_call_and_ends_with_its_output() -> None:
    out = codeact.run(LOOP, PARAMS, [])
    assert (out.tool, out.args, out.calls) == ("read_sensor", {"name": "temp"}, 0)
    out = codeact.run(LOOP, PARAMS, [{"value": 180.1}])
    assert out.tool == "read_sensor" and out.printed == "180.1\n"  # the same path, one call further
    out = codeact.run(LOOP, PARAMS, [{"value": 180.1}, {"value": 180.4}, {"value": 181.0}])
    assert out.tool is None and out.error is None and out.printed == "180.1\n180.4\n181.0\n" and out.calls == 3


@pytest.mark.parametrize("code, says", [
    ("import os", "Import is not allowed"),
    ("x = ().__class__", "attribute '__class__' is not allowed"),
    ("__import__('os')", "name '__import__' is not allowed"),
    ("open('f')", "NameError"),
    ("x = (", "SyntaxError"),
])
def test_the_sandbox_refuses(code: str, says: str) -> None:
    out = codeact.run(code, PARAMS, [])
    assert out.tool is None and says in (out.error or "")


def test_the_call_limit_and_the_line_limit_stop_a_program() -> None:
    many = "while True:\n    read_sensor('temp')\n"
    out = codeact.run(many, PARAMS, [{}] * codeact.MAX_CALLS)
    assert out.tool is None and "call limit" in (out.error or "") and out.calls == codeact.MAX_CALLS
    out = codeact.run("while True:\n    pass\n", PARAMS, [])
    assert out.tool is None and "TimeoutError" in (out.error or "")


PROGRAM = ("t = read_sensor(name='temp')\n"
           "set_coolant(pct=55 if t['value'] is not None and t['value'] > 180 else 50)\n"
           "print('after', read_sensor(name='temp')['value'])\n")


def program_then_reads(body: dict[str, Any], n: int) -> dict[str, Any]:  # depends only on the conversation
    k = sum(1 for m in body["messages"] if m["role"] == "assistant")
    if k == 0:
        return completion(call("python", {"code": PROGRAM}, cid="p1"))
    return completion(call("python", {"code": "read_sensor('pressure')"}, cid=f"p{k + 1}"))


def test_one_model_call_drives_several_steps_and_the_result_comes_back_once() -> None:
    _, recs, server = llm_run(program_then_reads, horizon=6, action_mode="code")
    assert [r["tool"] for r in recs[:4]] == ["read_sensor", "set_coolant", "read_sensor", "read_sensor"]
    assert [bool(r.get("llm_call")) for r in recs[:4]] == [True, False, False, True]
    tools = server.requests[0]["tools"]
    assert [t["function"]["name"] for t in tools] == ["python"]
    assert "read_sensor(name)" in tools[0]["function"]["description"]
    back = server.requests[1]["messages"][-1]
    assert back["role"] == "tool" and back["tool_call_id"] == "p1"
    result = json.loads(back["content"].split("\n")[0])["program_result"]
    assert [c["step"] for c in result["calls"]] == [0, 1, 2] and result["printed"].startswith("after ")


def test_a_run_killed_inside_a_program_resumes_it_where_it_was() -> None:
    spec = make_spec("llm", horizon=8, llm=LLMConfig(model="fake", action_mode="code").to_dict())

    def agent() -> LLMAgent:
        return LLMAgent(spec, get_family("reactor"), transport=httpx.MockTransport(FakeServer(program_then_reads)))

    whole = Store(":memory:")
    Runner(whole, runs_dir=None).start(spec, agent())
    crashed = Store(":memory:")
    with pytest.raises(SimulatedCrash):
        Runner(crashed, runs_dir=None).start(spec, agent(), crash_after=1)  # after the program's second call
    Runner(crashed, runs_dir=None).resume(spec.run_id, agent())

    def key(store: Store) -> list[Any]:
        return [(r["step"], r["tool"], r["args"], r["truth"]["T"]) for r in store.records(spec.run_id)]

    assert key(crashed) == key(whole)


def test_json_mode_is_unchanged() -> None:
    assert "action_mode" not in LLMConfig(model="fake").to_dict()
    _, _, server = llm_run(lambda body, n: completion(call("read_sensor", {"name": "temp"})), horizon=2)
    assert "python" not in [t["function"]["name"] for t in server.requests[0]["tools"]]
    assert run  # conftest helper imported for the spec builder above
