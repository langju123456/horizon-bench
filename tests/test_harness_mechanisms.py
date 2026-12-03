"""T20 harness mechanisms against an in-process fake model: each one does what it says, takes no hidden steps,
prices every call, keeps the event log rebuildable, and stays off unless its variant is named."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from conftest import make_spec, run
from horizon_bench.agents import mechanisms as mech
from horizon_bench.agents.llm import LLMAgent, LLMConfig
from horizon_bench.events import rebuild
from horizon_bench.family import get_family
from horizon_bench.store import Store
from test_compaction import assert_valid_sequence
from test_llm_agent import FakeServer, call, completion

STATE = {"open_items": [{"id": "A1", "what": "temperature drifting up", "since_step": 3}],
         "facts": [{"fact": "coolant set to 55", "record_ids": [], "step": 2}], "commitments": [], "done": [],
         "notes_written": []}


def tool_names(body: dict[str, Any]) -> list[str]:
    return [t["function"]["name"] for t in body.get("tools") or []]


def side(name: str, args: dict[str, Any], pt: int = 400, ct: int = 60) -> dict[str, Any]:
    msg = {"role": "assistant", "content": "", "tool_calls": [call(name, args, cid="s")]}
    return {"choices": [{"message": msg}], "usage": {"prompt_tokens": pt, "completion_tokens": ct}}


def go(family: str, reply: Any, variants: list[str], horizon: int = 30, session_len: int = 100,
       **cfg: Any) -> tuple[Any, Store, FakeServer, dict[str, Any]]:
    spec = make_spec("llm", family=family, horizon=horizon, session_len=session_len, variants=variants,
                     prices={"fake": [1.0, 2.0], "strong": [10.0, 20.0]},
                     llm=LLMConfig(model="fake", **cfg).to_dict())
    server = FakeServer(reply)
    v, store = run(spec, LLMAgent(spec, get_family(family), transport=httpx.MockTransport(server)))
    return spec, store, server, v


def rebuilds(spec: Any, store: Store) -> None:
    rebuilt = rebuild(store.events(spec.run_id))
    assert rebuilt and all(r.ok for r in rebuilt)


def reactor_operator(body: dict[str, Any], n: int = 0) -> dict[str, Any]:
    if "submit_state" in tool_names(body):
        return side("submit_state", STATE)
    k = sum(1 for m in body["messages"] if m["role"] == "tool")
    return completion(call("read_sensor", {"name": "temp"}, cid=f"a{k}"),
                      call("set_coolant", {"pct": 50 + k % 7}, cid=f"b{k}"))


# ---- off unless named ---------------------------------------------------------------------------
def test_no_mechanism_runs_without_its_variant_and_the_config_keeps_its_shape() -> None:
    assert "route_model" not in LLMConfig(model="m").to_dict()
    _, _, server, _ = go("reactor", reactor_operator, [], horizon=8, context_budget_tokens=10**6)
    assert all("submit_state" not in tool_names(b) and "handle_alarm" not in tool_names(b) for b in server.requests)


# ---- ctx_compact ---------------------------------------------------------------------------------
def test_ctx_compact_replaces_old_turns_by_a_state_without_a_step_and_rebuilds() -> None:
    spec, store, server, _ = go("reactor", reactor_operator, ["ctx_compact"], horizon=40, context_budget_tokens=4500)
    state_calls = [b for b in server.requests if "submit_state" in tool_names(b)]
    assert state_calls, "the budget was meant to force a compaction"
    after = [b for b in server.requests
             if any("replaced by this state" in str(m.get("content")) for m in b["messages"])]
    assert after and STATE["open_items"][0]["what"] in after[0]["messages"][1]["content"]
    for body in server.requests:
        assert_valid_sequence(body["messages"])
    records = store.records(spec.run_id)
    marked = [r for r in records if "ctx_compact" in (r.get("middleware") or "")]
    assert marked and all(r["tool"] is not None for r in marked)  # the step still acted: no step spent
    assert marked[0]["prompt_tokens"] >= 400  # the state call is priced on its step
    # the system prompt and tool list stay byte-identical: the cacheable prefix survives
    mains = [b for b in server.requests if "submit_state" not in tool_names(b)]
    assert len({json.dumps([b["messages"][0], b["tools"]]) for b in mains}) == 1
    rebuilds(spec, store)


def test_ctx_compact_carries_a_state_into_the_next_session_instead_of_an_empty_context() -> None:
    spec, store, server, _ = go("reactor", reactor_operator, ["ctx_compact"], horizon=24, session_len=10,
                                context_budget_tokens=10**6)
    firsts = [b for b in server.requests if "submit_state" not in tool_names(b)
              and any("replaced by a state the harness carries" in str(m.get("content")) for m in b["messages"])]
    assert firsts
    assert any("State carried over" in str(m.get("content")) for m in firsts[0]["messages"])
    rebuilds(spec, store)


# ---- subagent_item -------------------------------------------------------------------------------
def rental_tickets() -> tuple[str, str]:
    from horizon_bench.env.rental_world import RentalWorld
    w = RentalWorld(0, 30)
    first = [t["id"] for t in w.s.tickets if t["arrive_step"] == 0]
    return first[0], first[1]


def test_subagent_item_works_a_ticket_in_its_own_context_and_hands_back_only_the_result() -> None:
    mine, other = rental_tickets()

    def reply(body: dict[str, Any], n: int) -> dict[str, Any]:
        names = tool_names(body)
        last = body["messages"][-1]
        if "submit_result" in names:  # the subagent
            assert "list_tickets" not in names and "finish" not in names
            k = sum(1 for m in body["messages"] if m["role"] == "tool")
            if k == 0:
                return completion(call("get_ticket", {"ticket_id": mine}, cid="g"))
            if k == 1:
                return completion(call("escalate", {"ticket_id": other, "reason": "x"}, cid="o"))
            assert "OUT OF SCOPE" in last["content"]
            return completion(call("submit_result", {"outcome": "open", "summary": "looked at it",
                                                     "record_ids": []}, cid="r"))
        assert "handle_ticket" in names and "reply" not in names  # the orchestrator
        if not any(m["role"] == "tool" for m in body["messages"]):
            return completion(call("handle_ticket", {"ticket_id": mine, "instructions": "check it"}, cid="h"))
        result = json.loads(next(m for m in body["messages"] if m["role"] == "tool")["content"])
        assert result["result"]["ticket_id"] == mine and result["result"]["outcome"] == "open"
        assert not any("get_ticket" in json.dumps(m) for m in body["messages"])  # sub turns never reach it
        return completion(call("finish", {"report": {"handled": [], "summary": ""}}, cid="f"))

    spec, store, server, v = go("rental", reply, ["subagent_item"], horizon=12)
    records = store.records(spec.run_id)
    assert not any(r["tool"] == "escalate" for r in records)  # the out-of-scope call never ran
    assert v["end_reason"] == "finished"
    assert sum(r["prompt_tokens"] for r in records) == 100 * len(server.requests)  # every call priced
    assert any("subagent:" in (r.get("middleware") or "") for r in records)
    for body in server.requests:
        assert_valid_sequence(body["messages"])
    rebuilds(spec, store)


def test_subagent_item_transfers_to_reactor_alarms_and_refuses_families_without_items() -> None:
    assert mech.handle_tool(mech.WORK_ITEMS["reactor"])["function"]["name"] == "handle_alarm"
    spec = make_spec("llm", family="quant_factor", variants=["subagent_item"], llm=LLMConfig(model="f").to_dict())
    with pytest.raises(ValueError, match="work-item interface"):
        LLMAgent(spec, get_family("quant_factor"))


# ---- route_pro -----------------------------------------------------------------------------------
def test_route_pro_sends_the_calls_after_a_refusal_to_the_stronger_model_within_the_cap() -> None:
    mine, _ = rental_tickets()

    def reply(body: dict[str, Any], n: int) -> dict[str, Any]:
        if n <= 2:
            refund = {"ticket_id": mine, "contract_id": "C-x", "amount": 1}
            return completion(call("refund_deposit", refund, cid=f"d{n}"))
        return completion(call("get_ticket", {"ticket_id": mine}, cid=f"g{n}"))

    spec, store, server, _ = go("rental", reply, ["rules_code", "route_pro"], horizon=10, route_model="strong",
                                route_calls=2, route_budget=3)
    models = [b["model"] for b in server.requests]
    assert models[0] == "fake" and models[1] == "strong"  # the refusal of call 1 routes call 2
    assert models.count("strong") == 3  # the cap
    marks = [r.get("middleware") or "" for r in store.records(spec.run_id)]
    assert sum("route_pro:strong:refusal:DENIED" in m for m in marks) >= 1
    for r in store.records(spec.run_id):  # a routed step is priced at the stronger model, the others at the run's
        if r.get("answer_model") == "strong":
            per_m = 10.0 * r["prompt_tokens"] + 20.0 * r["completion_tokens"]
            assert abs(r["cost_usd"] - per_m / 1e6) < 1e-9, r
        elif r.get("llm_call"):
            assert abs(r["cost_usd"] - (1.0 * r["prompt_tokens"] + 2.0 * r["completion_tokens"]) / 1e6) < 1e-9, r
    assert sum(1 for r in store.records(spec.run_id) if r.get("answer_model") == "strong") == 3
    rebuilds(spec, store)


# ---- self_check ----------------------------------------------------------------------------------
def test_self_check_holds_a_finish_the_critic_objects_to_once_and_lets_the_second_through() -> None:
    def reply(body: dict[str, Any], n: int) -> dict[str, Any]:
        if "submit_review" in tool_names(body):
            assert "Final report" in body["messages"][1]["content"]
            return side("submit_review", {"verdict": "revise", "objections": [
                {"claim": "event at step 3", "problem": "no tool result shows it", "evidence_step": None}]})
        last = body["messages"][-1]
        if last["role"] == "tool" and "self-check" in last["content"]:
            return completion(call("finish", {"report": {"events": [], "status": "normal"}}, cid="f2"))
        if n == 1:
            return completion(call("read_sensor", {"name": "temp"}, cid="r"))
        return completion(call("finish", {"report": {"events": [{"type": "feed_surge", "step": 3}],
                                                     "status": "normal"}}, cid="f1"))

    spec, store, server, v = go("reactor", reply, ["self_check"], horizon=12)
    reviews = [b for b in server.requests if "submit_review" in tool_names(b)]
    assert len(reviews) == 1 and v["end_reason"] == "finished"
    held = [r for r in store.records(spec.run_id) if "self_check" in (r.get("middleware") or "")]
    assert held[0]["tool"] is None and held[0]["prompt_tokens"] >= 400
    rebuilds(spec, store)


def test_self_check_reviews_a_ticket_closed_as_resolved_and_sends_it_when_accepted() -> None:
    mine, _ = rental_tickets()

    def reply(body: dict[str, Any], n: int) -> dict[str, Any]:
        if "submit_review" in tool_names(body):
            assert f"Closing {mine}" in body["messages"][1]["content"]
            return side("submit_review", {"verdict": "accept", "objections": []})
        return completion(call("reply", {"ticket_id": mine, "text": "好的", "cites": [], "outcome": "resolved"},
                               cid=f"x{n}"))

    spec, store, server, _ = go("rental", reply, ["self_check"], horizon=6)
    assert len([b for b in server.requests if "submit_review" in tool_names(b)]) == 1  # once per item
    first = store.records(spec.run_id)[0]
    assert first["tool"] == "reply" and "self_check" in first["middleware"]
    rebuilds(spec, store)


def test_self_check_list_gives_the_critic_the_familys_closed_flaw_list() -> None:
    systems: list[str] = []

    def reply(body: dict[str, Any], n: int) -> dict[str, Any]:
        if "submit_review" in tool_names(body):
            systems.append(body["messages"][0]["content"])
            return side("submit_review", {"verdict": "accept", "objections": []})
        if n == 1:
            return completion(call("backtest", {"expression": "Rank($close)", "period": "validation"}, cid="b"))
        return completion(call("finish", {"report": {"expression": "Rank($close)", "validation_run_id": "bt-1",
                                                     "trials": 1, "claims": [], "summary": "one try"}}, cid="f"))

    spec, store, _, v = go("quant_factor", reply, ["self_check_list"], horizon=6)
    assert v["end_reason"] == "finished" and systems == [mech.CRITIC_FLAWS["quant_factor"]]
    rebuilds(spec, store)
    systems.clear()
    go("quant_factor", reply, ["self_check"], horizon=6)
    assert systems == [mech.CRITIC_SYSTEM]  # the generic critic is unchanged


def test_with_a_pinned_dictionary_the_critic_also_reads_the_agents_task() -> None:
    seen: list[str] = []

    def reply(body: dict[str, Any], n: int) -> dict[str, Any]:
        if "submit_review" in tool_names(body):
            seen.append(body["messages"][1]["content"])
            return side("submit_review", {"verdict": "accept", "objections": []})
        return completion(call("finish", {"report": {"expression": "Rank($close)", "validation_run_id": "bt-1",
                                                     "trials": 0, "claims": [], "summary": "none"}}, cid=f"f{n}"))

    go("quant_factor", reply, ["self_check_list", "pin_dictionary"], horizon=4)
    go("quant_factor", reply, ["self_check_list"], horizon=4)
    assert "Data dictionary" in seen[0] and "Data dictionary" not in seen[1]
