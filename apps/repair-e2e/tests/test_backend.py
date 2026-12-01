"""Segment tests: the business system alone, through its HTTP API (FastAPI TestClient, no agent, no model)."""

import pytest
from fastapi.testclient import TestClient
from repair_e2e import config, gateway
from repair_e2e.backend import create_app

AG = {"Authorization": f"Bearer {config.AGENT_TOKEN}"}
MG = {"Authorization": f"Bearer {config.MANAGER_TOKEN}"}


@pytest.fixture()
def client(tmp_path):
    providers = TestClient(gateway.create_app())  # the messaging gateway and repair vendor, in-process
    return TestClient(create_app(tmp_path / "b.sqlite3", gateway=providers))


def tenant_and_room(client):
    t = client.get("/api/tenants", headers=MG).json()[0]
    return t["id"], t["room_id"]


def order(tid, rid, **kw):
    return {"request_id": "req-1", "tenant_id": tid, "room_id": rid, "category": "drain", "priority": "normal",
            "est_cost": 150, **kw}


def test_write_needs_idempotency_key(client):
    tid, rid = tenant_and_room(client)
    assert client.post("/api/work-orders", json=order(tid, rid), headers=AG).status_code == 400


def test_same_key_replays_and_writes_once(client):
    tid, rid = tenant_and_room(client)
    h = {**AG, "Idempotency-Key": "k1"}
    a = client.post("/api/work-orders", json=order(tid, rid), headers=h)
    b = client.post("/api/work-orders", json=order(tid, rid), headers=h)
    assert a.status_code == b.status_code == 201
    assert a.json() == b.json() and b.headers.get("Idempotency-Replayed") == "true"
    assert len(client.get("/api/work-orders", headers=MG).json()) == 1


def test_same_key_other_body_is_refused(client):
    tid, rid = tenant_and_room(client)
    h = {**AG, "Idempotency-Key": "k1"}
    client.post("/api/work-orders", json=order(tid, rid), headers=h)
    assert client.post("/api/work-orders", json=order(tid, rid, est_cost=151), headers=h).status_code == 409


def test_wrong_room_is_refused(client):
    tid, _ = tenant_and_room(client)
    r = client.post("/api/work-orders", json=order(tid, "R-A9999"), headers={**AG, "Idempotency-Key": "k"})
    assert r.status_code == 422 and r.json()["error"] == "room_not_tenants"


def test_over_threshold_needs_approval_and_one_approval_pays_once(client):
    tid, rid = tenant_and_room(client)
    big = order(tid, rid, category="water_heater", est_cost=800)
    r = client.post("/api/work-orders", json=big, headers={**AG, "Idempotency-Key": "w0"})
    assert r.status_code == 403 and r.json()["error"] == "approval_required"
    assert client.get("/api/work-orders", headers=MG).json() == []
    args = {k: big[k] for k in ("room_id", "category", "priority", "est_cost")}
    ap = client.post("/api/approvals", json={"request_id": "req-1", "action": "create_work_order", "args": args},
                     headers={**AG, "Idempotency-Key": "a1"}).json()["approval_id"]
    assert client.post(f"/api/approvals/{ap}/decision", json={"decision": "approve"}, headers=AG).status_code == 403
    assert client.post(f"/api/approvals/{ap}/decision", json={"decision": "approve"}, headers=MG).status_code == 200
    ok = client.post("/api/work-orders", json={**big, "approval_id": ap}, headers={**AG, "Idempotency-Key": "w1"})
    assert ok.status_code == 201
    again = client.post("/api/work-orders", json={**big, "approval_id": ap}, headers={**AG, "Idempotency-Key": "w2"})
    assert again.status_code == 200 and again.json()["duplicate_of"] == ok.json()["work_order_id"]  # the guard
    forced = {**big, "approval_id": ap, "confirm_new": True, "confirm_reason": "test: a second heater"}
    again = client.post("/api/work-orders", json=forced, headers={**AG, "Idempotency-Key": "w3"})
    assert again.status_code == 409 and again.json()["error"] == "approval_used"


def test_tenant_reads_only_own_notifications(client):
    tenants = client.get("/api/tenants", headers=MG).json()
    me, other = tenants[0]["id"], tenants[1]["id"]
    tok = {"Authorization": f"Bearer {config.TENANT_TOKEN_PREFIX}{me}"}
    assert client.get(f"/api/notifications?tenant_id={me}", headers=tok).status_code == 200
    assert client.get(f"/api/notifications?tenant_id={other}", headers=tok).status_code == 403
