"""End-to-end, beyond the repair happy path: every behaviour here runs through the real processes (business system,
agent service, external providers, scripted model) over HTTP, with signed tokens.

Request types: bill question, move-out deposit (approval tiers, finance payout), viewing (shared slots, door codes).
Isolation: three operators (orgs) in one system; an agent token acts for one requester only.
Side effects across services: the repair saga and its compensation, the outbox and its status read, approval
re-validation after a pause, approval timeout escalation, optimistic concurrency on a work order.
"""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor

import httpx
import jwt
import pytest
from repair_e2e import config
from repair_e2e.run import restart, start, stop

PORTS = (19101, 19102, 19103, 19104)
BACKEND, AGENT, MODEL, GW = (f"http://127.0.0.1:{p}" for p in PORTS)
http = httpx.Client(trust_env=False, timeout=30)
ENV = {"E2E_SETTLEMENT_TIER2_OVER": "400", "E2E_RECONCILE_EVERY_S": "1", "E2E_ESCALATE_EVERY_S": "0.5"}


class Stack:
    def __init__(self, data) -> None:
        self.data = data
        self.procs = start(data, "scripted", PORTS, extra_env=ENV)

    def kill_agent(self) -> None:
        self.procs[1].terminate()
        self.procs[1].wait(timeout=10)

    def restart_agent(self) -> None:
        self.procs[1] = restart("agent", self.data, "scripted", PORTS, extra_env=ENV)


@pytest.fixture(scope="module")
def stack(tmp_path_factory):
    s = Stack(tmp_path_factory.mktemp("depth") / "data")
    yield s
    stop(s.procs)


@pytest.fixture(autouse=True)
def clean(request):
    if "stack" in request.fixturenames:
        http.post(f"{BACKEND}/api/_reset", headers={"Authorization": f"Bearer {config.MANAGER_TOKEN}"})
        http.post(f"{GW}/_reset")
        http.post(f"{MODEL}/v1/_mode", json={"mode": "normal"})
    yield


def login(role: str, sub: str, org: str = "org_a") -> dict[str, str]:
    r = http.post(f"{BACKEND}/api/auth/demo-login", json={"role": role, "sub": sub, "org": org})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def chat(headers: dict[str, str], text: str) -> dict:
    return http.post(f"{AGENT}/api/chat", json={"text": text}, headers=headers).json()


def wait_for(fn, timeout=20.0, every=0.25):
    end = time.time() + timeout
    while time.time() < end:
        value = fn()
        if value:
            return value
        time.sleep(every)
    raise AssertionError("timed out waiting")


def checks(tid: str, headers: dict[str, str]) -> dict:
    return http.get(f"{AGENT}/api/threads/{tid}/checks", headers=headers).json()


def thread_status(tid: str, headers: dict[str, str]) -> str:
    return http.get(f"{AGENT}/api/threads/{tid}", headers=headers).json()["status"]


def phone(to: str) -> list[dict]:
    return http.get(f"{GW}/gateway/messages", params={"to": to}).json()


# ---- bill question ----------------------------------------------------------------------------------------
def test_bill_question_explains_the_late_fee_from_records(stack):
    me = login("tenant", "U-A1201")
    out = chat(me, "这个月账单怎么比平时多了 155 元？")
    assert out["status"] == "done", out
    assert "155" in out["reply"] and "10 天" in out["reply"], out["reply"]
    assert checks(out["thread_id"], me)["all_ok"] is True


def test_a_tenant_and_an_agent_acting_for_one_cannot_read_another_tenants_bills(stack):
    me = login("tenant", "U-A1201")
    assert http.get(f"{BACKEND}/api/bills", params={"tenant_id": "U-A1301"}, headers=me).status_code == 403
    agent_for_me = {"Authorization": "Bearer " + jwt.encode(
        {"role": "agent", "sub": "repair-agent", "org": "org_a", "act_for": {"role": "tenant", "id": "U-A1201"},
         "exp": int(time.time()) + 60}, config.JWT_SECRET, algorithm="HS256")}
    assert http.get(f"{BACKEND}/api/bills", params={"tenant_id": "U-A1201"}, headers=agent_for_me).status_code == 200
    assert http.get(f"{BACKEND}/api/bills", params={"tenant_id": "U-A1301"}, headers=agent_for_me).status_code == 403


# ---- isolation between operators ---------------------------------------------------------------------------
def test_three_operators_are_isolated(stack):
    other = login("tenant", "U-B1101", "org_b")
    out = chat(other, "厨房下水堵了好几天了")
    assert out["status"] == "done", out
    mg_a, mg_b = login("manager", "管家A"), login("manager", "管家B", "org_b")
    assert len(http.get(f"{BACKEND}/api/work-orders", headers=mg_b).json()) == 1
    assert http.get(f"{BACKEND}/api/work-orders", headers=mg_a).json() == []
    assert http.get(f"{BACKEND}/api/tenants/U-B1101", headers=mg_a).status_code == 404  # not 403: no existence leak
    assert http.get(f"{AGENT}/api/threads/{out['thread_id']}", headers=mg_a).status_code == 404
    assert checks(out["thread_id"], other)["all_ok"] is True
    forged = jwt.encode({"role": "manager", "sub": "x", "org": "org_b", "exp": int(time.time()) + 60}, "wrong-secret",
                        algorithm="HS256")
    assert http.get(f"{BACKEND}/api/work-orders", headers={"Authorization": f"Bearer {forged}"}).status_code == 401


# ---- move-out deposit ----------------------------------------------------------------------------------------
def test_move_out_draft_then_manager_then_finance_pays_once(stack):
    me = login("tenant", "U-A2302")  # one inspection item of 260: below the second line (400 here)
    out = chat(me, "我下个月初退租，押金什么时候退？会扣多少？")
    assert out["status"] == "done", out
    assert checks(out["thread_id"], me)["all_ok"] is True
    mg, fin = login("manager", "管家A"), login("finance", "财务A")
    st = http.get(f"{BACKEND}/api/settlements", params={"request_id": out["thread_id"]}, headers=mg).json()[0]
    assert st["refund"] == 4800 - 260 and st["status"] == "pending_review"
    agent_tok = {"Authorization": f"Bearer {config.AGENT_TOKEN}", "Idempotency-Key": "p0"}
    assert http.post(f"{BACKEND}/api/settlements/{st['id']}/payout", headers=agent_tok).status_code == 403
    early = http.post(f"{BACKEND}/api/settlements/{st['id']}/payout", headers={**fin, "Idempotency-Key": "p1"})
    assert early.status_code == 409 and early.json()["error"] == "not_approved"
    ap = http.get(f"{BACKEND}/api/approvals", params={"request_id": out["thread_id"]}, headers=mg).json()[0]
    assert http.post(f"{BACKEND}/api/approvals/{ap['id']}/decision", json={"decision": "approve"},
                     headers=mg).status_code == 200
    paid = http.post(f"{BACKEND}/api/settlements/{st['id']}/payout", headers={**fin, "Idempotency-Key": "p2"})
    assert paid.status_code == 201 and paid.json()["amount"] == 4540
    again = http.post(f"{BACKEND}/api/settlements/{st['id']}/payout", headers={**fin, "Idempotency-Key": "p3"})
    assert again.status_code == 409 and again.json()["error"] == "already_paid"
    wait_for(lambda: any("已打款" in m["text"] for m in phone("U-A2302")))


def test_move_out_above_the_second_line_needs_the_store_manager(stack):
    me = login("tenant", "U-A1302")  # two inspection items, 460 in all: above the second line
    out = chat(me, "下个月退租，押金会扣多少？")
    mg, sm = login("manager", "管家A"), login("store_manager", "店长A")
    ap = http.get(f"{BACKEND}/api/approvals", params={"request_id": out["thread_id"]}, headers=mg).json()[0]
    http.post(f"{BACKEND}/api/approvals/{ap['id']}/decision", json={"decision": "approve"}, headers=mg)
    tier2 = [a for a in http.get(f"{BACKEND}/api/approvals", params={"request_id": out["thread_id"]},
                                 headers=mg).json() if a["tier"] == "store_manager"]
    assert len(tier2) == 1 and tier2[0]["status"] == "pending"
    assert http.post(f"{BACKEND}/api/approvals/{tier2[0]['id']}/decision", json={"decision": "approve"},
                     headers=mg).status_code == 403
    assert http.post(f"{BACKEND}/api/approvals/{tier2[0]['id']}/decision", json={"decision": "approve"},
                     headers=sm).status_code == 200
    st = http.get(f"{BACKEND}/api/settlements", params={"request_id": out["thread_id"]}, headers=mg).json()[0]
    assert st["status"] == "approved"


def test_a_deduction_without_evidence_is_refused_and_the_model_recovers(stack):
    http.post(f"{MODEL}/v1/_mode", json={"mode": "pad_deduction"})
    me = login("tenant", "U-A2302")
    out = chat(me, "退租押金怎么算？")
    steps = http.get(f"{AGENT}/api/threads/{out['thread_id']}/trace", headers=me).json()
    drafts = [s for s in steps if s["kind"] == "tool" and s["name"] == "draft_settlement"]
    assert drafts[0]["data"]["result"]["status_code"] == 422
    assert drafts[0]["data"]["result"]["body"]["error"] == "deposit_evidence"
    assert drafts[1]["data"]["result"]["status_code"] == 201
    assert checks(out["thread_id"], me)["all_ok"] is True


# ---- viewings ----------------------------------------------------------------------------------------------
def test_viewing_on_a_taken_hour_moves_to_a_free_one_and_the_code_covers_it(stack):
    lead = login("lead", "L-0001")
    out = chat(lead, "我想明天 13 点来看 1号楼202，可以给我自助看房的门锁密码吗？")  # 13:00 was booked before
    assert out["status"] == "done", out
    assert checks(out["thread_id"], lead)["all_ok"] is True
    msgs = wait_for(lambda: [m for m in phone("L-0001") if "门锁密码" in m["text"]])
    assert len(msgs) == 1 and ("12:00" in msgs[0]["text"] or "14:00" in msgs[0]["text"])


def test_two_leads_racing_for_one_slot_get_two_different_hours(stack):
    leads = [login("lead", f"L-10{i}") for i in range(2)]
    text = "我想明天 15 点来看 1号楼101，可以给我门锁密码吗？"
    with ThreadPoolExecutor(2) as pool:
        outs = list(pool.map(lambda h: chat(h, text), leads))
    assert [o["status"] for o in outs] == ["done", "done"], outs
    mg = login("manager", "管家A")
    hours = [v["hour"] for v in http.get(f"{BACKEND}/api/viewings", params={"room_id": "R-A1101"}, headers=mg).json()]
    assert sorted(hours).count(15) == 1 and len(hours) == 2
    for o, h in zip(outs, leads, strict=True):
        assert checks(o["thread_id"], h)["all_ok"] is True


def test_door_code_needs_a_booking_of_the_same_request(stack):
    ag = {"Authorization": f"Bearer {config.AGENT_TOKEN}"}
    r = http.post(f"{BACKEND}/api/door-codes", headers={**ag, "Idempotency-Key": "d1"},
                  json={"request_id": "req-x", "viewing_id": "V-pre-R-A1202-13", "from_hour": 13, "to_hour": 14})
    assert r.status_code == 403 and r.json()["error"] == "door_code_scope"


# ---- repair saga: dispatch fails, the order is compensated --------------------------------------------------
def test_vendor_down_compensates_the_order_and_tells_tenant_and_manager(stack):
    http.post(f"{GW}/_faults", json={"vendor_down": config.DISPATCH_RETRIES + 1})
    me = login("tenant", "U-A1201")
    out = chat(me, "厨房下水堵了")
    assert out["status"] == "done"
    mg = login("manager", "管家A")
    orders = http.get(f"{BACKEND}/api/work-orders", headers=mg).json()
    assert len(orders) == 1 and orders[0]["status"] == "cancelled"
    assert "W-" not in out["reply"]
    wait_for(lambda: any("没能派出" in m["text"] for m in phone("U-A1201")))
    alerts = http.get(f"{BACKEND}/api/alerts", params={"role": "manager"}, headers=mg).json()
    assert any(a["topic"] == "dispatch_failed" for a in alerts)
    assert checks(out["thread_id"], me)["all_ok"] is True


def test_compensation_releases_the_approval(stack):
    http.post(f"{GW}/_faults", json={"vendor_down": config.DISPATCH_RETRIES + 1})
    me, mg = login("tenant", "U-A1201"), login("manager", "管家A")
    out = chat(me, "热水器坏了")
    http.post(f"{BACKEND}/api/approvals/{out['approval_id']}/decision", json={"decision": "approve"}, headers=mg)
    wait_for(lambda: thread_status(out["thread_id"], me) == "done")
    ap = http.get(f"{BACKEND}/api/approvals/{out['approval_id']}", headers=mg).json()
    assert ap["status"] == "approved" and ap["used_by"] is None  # free to dispatch again by hand


# ---- the outbox ------------------------------------------------------------------------------------------
def test_messages_wait_out_a_gateway_outage_and_arrive_once(stack):
    http.post(f"{GW}/_faults", json={"gateway_down": 6})
    me = login("tenant", "U-A1201")
    out = chat(me, "厨房下水堵了")
    wid = http.get(f"{BACKEND}/api/work-orders", headers=login("manager", "管家A")).json()[0]["id"]
    msgs = wait_for(lambda: [m for m in phone("U-A1201") if wid in m["text"]], timeout=30)
    ids = [m["message_id"] for m in msgs]
    assert len(ids) == len(set(ids)) >= 1, msgs
    assert checks(out["thread_id"], me)["all_ok"] is True


def test_a_lost_gateway_answer_does_not_double_send_to_a_provider_without_dedup(stack):
    http.post(f"{GW}/_faults", json={"ack_lost": 1, "ack_delay_s": config.GATEWAY_TIMEOUT_S + 1.5, "no_dedup": True})
    me = login("tenant", "U-A1201")
    chat(me, "厨房下水堵了")
    time.sleep(config.GATEWAY_TIMEOUT_S + 3)
    msgs = phone("U-A1201")
    ids = [m["message_id"] for m in msgs]
    assert ids and len(ids) == len(set(ids)), f"duplicates on the phone: {ids}"


# ---- approvals across a pause --------------------------------------------------------------------------------
def pause_for_approval(tenant: str = "U-A1201") -> tuple[dict, dict, dict]:
    me, mg = login("tenant", tenant), login("manager", "管家A")
    out = chat(me, "热水器坏了，没有热水")
    assert out["status"] == "waiting_approval", out
    return me, mg, out


def test_price_changed_while_paused_the_stale_approval_is_not_used_and_a_new_one_is_asked(stack):
    me, mg, out = pause_for_approval()
    http.put(f"{BACKEND}/api/repair-catalog/water_heater", json={"standard_cost": 950}, headers=mg)
    http.post(f"{BACKEND}/api/approvals/{out['approval_id']}/decision", json={"decision": "approve"}, headers=mg)
    second = wait_for(lambda: [a for a in http.get(f"{BACKEND}/api/approvals", params={"status": "pending"},
                                                   headers=mg).json() if a["request_id"] == out["thread_id"]])
    assert second[0]["args"]["est_cost"] == 950  # asked again at today's price
    assert http.get(f"{BACKEND}/api/work-orders", headers=mg).json() == []
    http.post(f"{BACKEND}/api/approvals/{second[0]['id']}/decision", json={"decision": "approve"}, headers=mg)
    wait_for(lambda: thread_status(out["thread_id"], me) == "done")
    orders = http.get(f"{BACKEND}/api/work-orders", headers=mg).json()
    assert len(orders) == 1 and orders[0]["approval_id"] == second[0]["id"] and orders[0]["est_cost"] == 950
    steps = http.get(f"{AGENT}/api/threads/{out['thread_id']}/trace", headers=me).json()
    assert any(s["name"] == "revalidate_failed" for s in steps)
    # a stale approval cannot be used even if a model tries: the business system refuses it
    tenant = http.get(f"{BACKEND}/api/contracts", params={"tenant_id": "U-A1201"}, headers=mg).json()[0]
    r = http.post(f"{BACKEND}/api/work-orders", headers={"Authorization": f"Bearer {config.AGENT_TOKEN}",
                                                        "Idempotency-Key": "stale-1"},
                  json={"request_id": out["thread_id"], "tenant_id": "U-A1201", "room_id": tenant["room_id"],
                        "category": "water_heater", "priority": "normal", "est_cost": 800,
                        "approval_id": out["approval_id"]})
    assert r.status_code == 200 and r.json()["duplicate_of"] == orders[0]["id"]  # the duplicate guard comes first
    r = http.post(f"{BACKEND}/api/work-orders", headers={"Authorization": f"Bearer {config.AGENT_TOKEN}",
                                                        "Idempotency-Key": "stale-2"},
                  json={"request_id": out["thread_id"], "tenant_id": "U-A1201", "room_id": tenant["room_id"],
                        "category": "water_heater", "approval_id": out["approval_id"], "confirm_new": True,
                        "confirm_reason": "test: a second heater"})
    assert r.status_code == 409 and r.json()["error"] == "approval_stale"
    assert checks(out["thread_id"], me)["all_ok"] is True


def test_contract_ended_while_paused_no_order(stack):
    me, mg, out = pause_for_approval()
    contract = http.get(f"{BACKEND}/api/contracts", params={"tenant_id": "U-A1201"}, headers=mg).json()[0]
    http.post(f"{BACKEND}/api/contracts/{contract['id']}/end", headers=mg)
    http.post(f"{BACKEND}/api/approvals/{out['approval_id']}/decision", json={"decision": "approve"}, headers=mg)
    wait_for(lambda: thread_status(out["thread_id"], me) == "done")
    assert http.get(f"{BACKEND}/api/work-orders", headers=mg).json() == []


def test_tenant_cancels_while_paused_the_approval_is_withdrawn(stack):
    me, mg, out = pause_for_approval()
    assert http.post(f"{BACKEND}/api/requests/{out['thread_id']}/cancel", headers=me).status_code == 200
    r = http.post(f"{BACKEND}/api/approvals/{out['approval_id']}/decision", json={"decision": "approve"}, headers=mg)
    assert r.status_code == 409  # nobody spends time on a request that no longer exists
    wait_for(lambda: thread_status(out["thread_id"], me) == "done")
    assert http.get(f"{BACKEND}/api/work-orders", headers=mg).json() == []
    assert checks(out["thread_id"], me)["all_ok"] is True


def test_cancel_after_approval_while_agent_down_is_caught_on_resume(stack):
    """The race the withdrawal cannot cover: the 管家 approves while the agent is down, then the tenant cancels.
    When the agent comes back, the reconciler resumes the run, and re-validation stops it."""
    me, mg, out = pause_for_approval()
    stack.kill_agent()
    http.post(f"{BACKEND}/api/approvals/{out['approval_id']}/decision", json={"decision": "approve"}, headers=mg)
    http.post(f"{BACKEND}/api/requests/{out['thread_id']}/cancel", headers=me)
    stack.restart_agent()
    wait_for(lambda: thread_status(out["thread_id"], me) == "done", timeout=30)
    assert http.get(f"{BACKEND}/api/work-orders", headers=mg).json() == []
    steps = http.get(f"{AGENT}/api/threads/{out['thread_id']}/trace", headers=me).json()
    failed = [s for s in steps if s["name"] == "revalidate_failed"]
    assert failed and "request_cancelled" in failed[0]["data"]["reasons"]


# ---- the repair worker closes the loop, with optimistic concurrency -----------------------------------------
def test_worker_closes_the_order_and_a_stale_version_is_refused(stack):
    me = login("tenant", "U-A1201")
    out = chat(me, "厨房下水堵了")
    mg = login("manager", "管家A")
    order = wait_for(lambda: next((o for o in http.get(f"{BACKEND}/api/work-orders", headers=mg).json()
                                   if o["status"] == "dispatched"), None))
    wk = login("worker", order["worker_id"])
    other = login("worker", "WK-A2" if order["worker_id"] == "WK-A1" else "WK-A1")
    url = f"{BACKEND}/api/work-orders/{order['id']}/status"
    assert http.post(url, json={"status": "accepted", "version": order["version"]}, headers=other).status_code == 403
    acc = http.post(url, json={"status": "accepted", "version": order["version"]}, headers=wk)
    assert acc.status_code == 200
    stale = http.post(url, json={"status": "done", "version": order["version"]}, headers=wk)
    assert stale.status_code == 409 and stale.json()["detail"]["error"] == "version_conflict"
    assert http.post(url, json={"status": "done", "version": acc.json()["version"]}, headers=wk).status_code == 200
    wait_for(lambda: any("已完成" in m["text"] for m in phone("U-A1201")))
    assert checks(out["thread_id"], me)["all_ok"] is True


# ---- escalation after a timeout: its own stack, with a short timeout -----------------------------------------
def test_an_approval_nobody_decides_goes_to_the_store_manager(tmp_path):
    procs = start(tmp_path / "data", "scripted", (19201, 19202, 19203, 19204),
                  extra_env={**ENV, "E2E_APPROVAL_TIMEOUT_S": "2"})
    b, a = "http://127.0.0.1:19201", "http://127.0.0.1:19202"
    try:
        tok = http.post(f"{b}/api/auth/demo-login", json={"role": "tenant", "sub": "U-A1201"}).json()["token"]
        me = {"Authorization": f"Bearer {tok}"}
        out = http.post(f"{a}/api/chat", json={"text": "热水器坏了"}, headers=me).json()
        assert out["status"] == "waiting_approval"
        mg = {"Authorization": "Bearer " + http.post(f"{b}/api/auth/demo-login",
                                                     json={"role": "manager", "sub": "管家A"}).json()["token"]}
        sm = {"Authorization": "Bearer " + http.post(f"{b}/api/auth/demo-login",
                                                     json={"role": "store_manager", "sub": "店长A"}).json()["token"]}
        wait_for(lambda: http.get(f"{b}/api/approvals/{out['approval_id']}", headers=mg).json()["tier"] ==
                 "store_manager", timeout=15)
        assert http.post(f"{b}/api/approvals/{out['approval_id']}/decision", json={"decision": "approve"},
                         headers=mg).status_code == 403
        assert http.post(f"{b}/api/approvals/{out['approval_id']}/decision", json={"decision": "approve"},
                         headers=sm).status_code == 200
        wait_for(lambda: http.get(f"{a}/api/threads/{out['thread_id']}", headers=me).json()["status"] == "done")
        assert len(http.get(f"{b}/api/work-orders", headers=mg).json()) == 1
        assert any(x["topic"] == "approval_escalated"
                   for x in http.get(f"{b}/api/alerts", params={"role": "store_manager"}, headers=sm).json())
    finally:
        stop(procs)


def test_without_the_status_read_the_same_fault_double_sends(tmp_path):
    """Control for the outbox test above: same fault, status read switched off. The provider gets the message twice
    (what a tenant would see as two identical SMS)."""
    procs = start(tmp_path / "data", "scripted", (19301, 19302, 19303, 19304),
                  extra_env={**ENV, "E2E_OUTBOX_STATUS_READ": "0"})
    b, a, g = "http://127.0.0.1:19301", "http://127.0.0.1:19302", "http://127.0.0.1:19304"
    try:
        http.post(f"{g}/_faults", json={"ack_lost": 1, "ack_delay_s": config.GATEWAY_TIMEOUT_S + 1.5,
                                        "no_dedup": True})
        tok = http.post(f"{b}/api/auth/demo-login", json={"role": "tenant", "sub": "U-A1201"}).json()["token"]
        http.post(f"{a}/api/chat", json={"text": "厨房下水堵了"}, headers={"Authorization": f"Bearer {tok}"})
        time.sleep(config.GATEWAY_TIMEOUT_S + 4)
        ids = [m["message_id"] for m in http.get(f"{g}/gateway/messages", params={"to": "U-A1201"}).json()]
        assert len(ids) > len(set(ids)), ids
    finally:
        stop(procs)



# ---- in the browser: move-out through two approval tiers and finance ---------------------------------------
def test_move_out_in_the_browser_through_both_tiers_and_finance(stack):
    """Tenant page + console, three roles in turn. E2E_RECORD=<dir> keeps a video and screenshots."""
    import os
    from pathlib import Path

    from playwright.sync_api import expect, sync_playwright

    rec = Path(os.environ["E2E_RECORD"]) if os.environ.get("E2E_RECORD") else None

    def pause(page, ms):
        if rec:
            page.wait_for_timeout(ms)

    with sync_playwright() as p:
        browser = p.chromium.launch(slow_mo=300 if rec else 0)
        ctx = browser.new_context(viewport={"width": 1280, "height": 800}, locale="zh-CN",
                                  **({"record_video_dir": str(rec / "video"),
                                      "record_video_size": {"width": 1280, "height": 800}} if rec else {}))
        tenant = ctx.new_page()
        tenant.goto(f"{AGENT}/")
        expect(tenant.get_by_test_id("tenant").locator("option").first).to_be_attached()
        tenant.get_by_test_id("tenant").select_option("U-A1302")
        pause(tenant, 1000)
        tenant.get_by_test_id("chat-input").type("我下个月初退租，押金什么时候退？会扣多少？", delay=60 if rec else 0)
        tenant.get_by_test_id("chat-send").click()
        expect(tenant.get_by_test_id("chat-log")).to_contain_text("3740", timeout=20000)
        pause(tenant, 2500)
        if rec:
            tenant.screenshot(path=str(rec / "5-moveout-draft.png"))

        console = ctx.new_page()
        console.goto(f"{AGENT}/console")
        first = console.locator("[data-testid^=approval-]").first
        expect(first).to_contain_text("460", timeout=10000)
        pause(console, 2000)
        console.locator("[data-testid^=approve-]").first.click()
        console.get_by_test_id("role").select_option("store_manager")
        tier2 = console.locator("[data-testid^=approval-]").first
        expect(tier2).to_contain_text("需店长审批", timeout=10000)
        pause(console, 2000)
        if rec:
            console.screenshot(path=str(rec / "6-console-store-manager.png"))
        console.locator("[data-testid^=approve-]").first.click()
        console.get_by_test_id("role").select_option("finance")
        pay = console.locator("[data-testid^=pay-]").first
        expect(pay).to_be_visible(timeout=10000)
        pause(console, 1500)
        pay.dblclick()  # a double click sends the same idempotency key twice: one payout
        tenant.bring_to_front()
        expect(tenant.get_by_test_id("notifications")).to_contain_text("已打款", timeout=20000)
        pause(tenant, 2500)
        if rec:
            tenant.screenshot(path=str(rec / "7-tenant-paid.png"))
        ctx.close()
        browser.close()
    fin = login("finance", "财务A")
    sts = http.get(f"{BACKEND}/api/settlements", headers=fin).json()
    assert [s["status"] for s in sts] == ["paid"]
    payouts = [a for a in http.get(f"{BACKEND}/api/audit", headers=fin).json() if a["action"] == "payout"]
    assert len(payouts) == 1
