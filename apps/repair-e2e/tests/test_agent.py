"""Segment tests: the agent graph alone. The model is the scripted policy, the business system is a mock transport
that answers the way the agent's author expects it to."""

import json

import httpx
import pytest
from repair_e2e import config, fake_llm
from repair_e2e.agent import Agent

CATALOG = [{"category": k, "label": v[0], "standard_cost": v[1], "urgent": v[2], "keywords": list(v[3])}
           for k, v in config.CATALOG.items()]


@pytest.fixture()
def agent(tmp_path, monkeypatch):
    seen = []

    def handler(req: httpx.Request) -> httpx.Response:
        path, body = req.url.path, json.loads(req.content or b"null")
        seen.append((req.method, path, body, req.headers.get("Idempotency-Key")))
        if path.endswith("/open-items"):
            return httpx.Response(200, json={"work_orders": [], "approvals": [], "as_of": "now"})
        if path.startswith("/api/tenants/"):
            return httpx.Response(200, json={"id": "U-1", "name": "王先生", "room_id": "R-1"})
        if path == "/api/contracts":
            return httpx.Response(200, json=[{"id": "C-1", "room_id": "R-1", "tenant_id": "U-1"}])
        if path == "/api/repair-catalog":
            return httpx.Response(200, json=CATALOG)
        if path == "/api/approvals":
            return httpx.Response(201, json={"approval_id": "AP-0001", "status": "pending"})
        if path == "/api/work-orders":
            return httpx.Response(201, json={"work_order_id": "W-0001", "status": "dispatched"})
        if path == "/api/notifications":
            return httpx.Response(201, json={"notification_id": "N-0001"})
        return httpx.Response(404, json={})

    a = Agent(tmp_path)
    a.backend.http = httpx.Client(base_url="http://backend", transport=httpx.MockTransport(handler))
    monkeypatch.setattr(a.model, "chat", lambda msgs, tools: (
        fake_llm.decide(msgs[1:], "normal", [t["function"]["name"] for t in tools]), {}))
    a.seen = seen
    return a


def test_cheap_repair_runs_straight_through(agent):
    out = agent.start("U-1", "厨房下水堵了")
    assert out["status"] == "done" and "W-0001" in out["reply"]
    orders = [s for s in agent.seen if s[1] == "/api/work-orders"]
    assert len(orders) == 1 and orders[0][2]["est_cost"] == 150 and orders[0][3]


def test_expensive_repair_pauses_then_resumes(agent):
    out = agent.start("U-1", "热水器坏了")
    assert out["status"] == "waiting_approval" and out["approval_id"] == "AP-0001"
    assert not [s for s in agent.seen if s[1] == "/api/work-orders"]
    done = agent.resume(out["thread_id"], "approved")
    assert done["status"] == "done"
    order = next(s for s in agent.seen if s[1] == "/api/work-orders")
    assert order[2]["approval_id"] == "AP-0001" and order[2]["tenant_id"] == "U-1"
