import httpx

from horizon_bench.agents import llm
from horizon_bench.agents.llm import LLMAgent, LLMConfig
from horizon_bench.env.annual_handoff import ANNUAL_HANDOFF
from horizon_bench.spec import RunSpec


def agent_with(statuses, monkeypatch):
    waits: list[float] = []
    monkeypatch.setattr(llm.time, "sleep", waits.append)
    seen = iter(statuses)

    def reply(_: httpx.Request) -> httpx.Response:
        code = next(seen)
        return httpx.Response(code, headers={"retry-after": "3"} if code == 503 else {}, json={"ok": code})

    spec = RunSpec(run_id="retry", batch="test", family="annual_handoff", policy="llm", tools="rich",
                   horizon=12, session_len=12, seed=0, seed_index=0, split="dev",
                   llm=LLMConfig(model="fake").to_dict())
    return LLMAgent(spec, ANNUAL_HANDOFF, transport=httpx.MockTransport(reply)), waits


def test_rate_limit_waits_and_resends_instead_of_failing(monkeypatch):
    agent, waits = agent_with([429, 503, 200], monkeypatch)
    assert agent._post({}).status_code == 200
    assert waits == [2.0, 3.0]  # backoff, then the provider's Retry-After


def test_other_errors_and_persistent_limits_are_returned_as_before(monkeypatch):
    agent, waits = agent_with([500], monkeypatch)
    assert agent._post({}).status_code == 500 and waits == []
    agent, waits = agent_with([429] * (llm.RATE_RETRIES + 1), monkeypatch)
    assert agent._post({}).status_code == 429 and len(waits) == llm.RATE_RETRIES
