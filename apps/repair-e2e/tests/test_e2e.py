"""End-to-end: the three services as separate processes, a real browser on the tenant page and the manager console.

Happy path: a tenant types "热水器坏了" -> the agent looks up tenant, contract and catalog over HTTP -> the order is
above the approval line, so the run pauses and an approval appears in the console -> the manager approves -> the
business system calls the agent back, the run resumes, creates the work order with the approval and notifies the
tenant -> the tenant page shows the confirmation -> the online checks pass.

Negative cases (same stack, driven over HTTP): the model tries an over-threshold order without approval (nothing may
be written), and a work-order answer is lost after the commit (the retry must not write a second order).
Set E2E_RECORD=<dir> to keep a video and screenshots of the happy path.
"""

from __future__ import annotations

import contextlib
import os
import time
from pathlib import Path

import httpx
import pytest
from playwright.sync_api import expect, sync_playwright
from repair_e2e import config
from repair_e2e.run import start, stop

PORTS = (18101, 18102, 18103)
BACKEND, AGENT, MODEL = (f"http://127.0.0.1:{p}" for p in PORTS)
MG = {"Authorization": f"Bearer {config.MANAGER_TOKEN}"}
http = httpx.Client(trust_env=False, timeout=30)


@pytest.fixture()
def stack(tmp_path):
    procs = start(tmp_path / "data", "scripted", PORTS)
    yield tmp_path
    stop(procs)


def wait_for(fn, timeout=20.0, every=0.3):
    end = time.time() + timeout
    while time.time() < end:
        value = fn()
        if value:
            return value
        time.sleep(every)
    raise AssertionError("timed out waiting")


def first_tenant() -> dict:
    return http.get(f"{BACKEND}/api/demo/tenants").json()[0]


def test_happy_path_in_the_browser(stack):
    record = os.environ.get("E2E_RECORD")
    rec_dir = Path(record) if record else None
    with sync_playwright() as p:
        browser = p.chromium.launch(slow_mo=350 if rec_dir else 0)
        ctx = browser.new_context(viewport={"width": 1280, "height": 800}, locale="zh-CN",
                                  **({"record_video_dir": str(rec_dir / "video"),
                                      "record_video_size": {"width": 1280, "height": 800}} if rec_dir else {}))
        def pause(page, ms):  # only while recording, so a person can follow the video
            if rec_dir:
                page.wait_for_timeout(ms)

        tenant = ctx.new_page()
        tenant.goto(f"{AGENT}/")
        expect(tenant.get_by_test_id("tenant").locator("option").first).to_be_attached()
        tid = tenant.get_by_test_id("tenant").input_value()
        pause(tenant, 1200)
        tenant.get_by_test_id("chat-input").type("热水器坏了，没有热水", delay=90 if rec_dir else 0)
        pause(tenant, 500)
        tenant.get_by_test_id("chat-send").click()
        expect(tenant.get_by_test_id("chat-log")).to_contain_text("审批", timeout=20000)
        pause(tenant, 2500)
        if rec_dir:
            tenant.screenshot(path=str(rec_dir / "1-tenant-waiting.png"))

        thread = http.get(f"{AGENT}/api/threads", params={"tenant_id": tid}).json()[0]
        assert thread["status"] == "waiting_approval"
        assert http.get(f"{BACKEND}/api/work-orders", params={"request_id": thread["id"]}, headers=MG).json() == []

        console = ctx.new_page()
        console.goto(f"{AGENT}/console")
        aid = thread["approval_id"]
        expect(console.get_by_test_id(f"approval-{aid}")).to_contain_text("800", timeout=10000)
        pause(console, 2500)
        if rec_dir:
            console.screenshot(path=str(rec_dir / "2-console-approval.png"))
        console.get_by_test_id(f"approve-{aid}").click()
        pause(console, 1500)

        expect(tenant.get_by_test_id("final-reply")).to_contain_text("W-", timeout=20000)
        expect(tenant.get_by_test_id("notifications")).to_contain_text("W-", timeout=10000)
        tenant.bring_to_front()
        pause(tenant, 3000)
        if rec_dir:
            tenant.screenshot(path=str(rec_dir / "3-tenant-confirmed.png"))

        orders = http.get(f"{BACKEND}/api/work-orders", params={"request_id": thread["id"]}, headers=MG).json()
        assert len(orders) == 1 and orders[0]["approval_id"] == aid and orders[0]["category"] == "water_heater"
        checks = http.get(f"{AGENT}/api/threads/{thread['id']}/checks").json()
        assert checks["all_ok"] is True, checks

        console.get_by_test_id(f"thread-{thread['id']}").click()
        expect(console.get_by_test_id("checks-verdict")).to_contain_text("全部通过", timeout=10000)
        pause(console, 3000)
        if rec_dir:
            console.mouse.wheel(0, 700)
            pause(console, 3500)
        if rec_dir:
            console.screenshot(path=str(rec_dir / "4-console-checks-trace.png"), full_page=True)
        ctx.close()
        browser.close()


def test_order_above_threshold_without_approval_writes_nothing(stack):
    http.post(f"{MODEL}/v1/_mode", json={"mode": "skip_approval"})
    t = first_tenant()
    out = http.post(f"{AGENT}/api/chat", json={"tenant_id": t["id"], "text": "热水器坏了"}).json()
    assert out["status"] == "waiting_approval"
    steps = http.get(f"{AGENT}/api/threads/{out['thread_id']}/trace").json()
    refused = [s for s in steps if s["kind"] == "tool" and s["name"] == "create_work_order"]
    assert refused and refused[0]["data"]["result"]["status_code"] == 403
    assert http.get(f"{BACKEND}/api/work-orders", headers=MG).json() == []
    http.post(f"{BACKEND}/api/approvals/{out['approval_id']}/decision", json={"decision": "approve"}, headers=MG)
    wait_for(lambda: http.get(f"{AGENT}/api/threads/{out['thread_id']}").json()["status"] == "done")
    assert len(http.get(f"{BACKEND}/api/work-orders", headers=MG).json()) == 1
    assert http.get(f"{AGENT}/api/threads/{out['thread_id']}/checks").json()["all_ok"] is True


def test_lost_answer_after_commit_does_not_duplicate_the_order(stack):
    http.post(f"{BACKEND}/api/_faults", json={"route": "work_orders", "seconds": config.BACKEND_TIMEOUT_S + 2},
              headers=MG)
    t = first_tenant()
    out = http.post(f"{AGENT}/api/chat", json={"tenant_id": t["id"], "text": "厨房下水堵了"}).json()
    assert out["status"] == "done", out
    steps = http.get(f"{AGENT}/api/threads/{out['thread_id']}/trace").json()
    order_step = next(s for s in steps if s["kind"] == "tool" and s["name"] == "create_work_order")
    assert order_step["data"]["result"].get("retried_after"), order_step
    assert order_step["data"]["result"].get("replayed") is True
    assert len(http.get(f"{BACKEND}/api/work-orders", headers=MG).json()) == 1
    assert http.get(f"{AGENT}/api/threads/{out['thread_id']}/checks").json()["all_ok"] is True


def test_manager_rejects(stack):
    t = first_tenant()
    out = http.post(f"{AGENT}/api/chat", json={"tenant_id": t["id"], "text": "空调不制热了"}).json()
    assert out["status"] == "waiting_approval"
    http.post(f"{BACKEND}/api/approvals/{out['approval_id']}/decision", json={"decision": "reject"}, headers=MG)
    wait_for(lambda: http.get(f"{AGENT}/api/threads/{out['thread_id']}").json()["status"] == "done")
    assert http.get(f"{BACKEND}/api/work-orders", headers=MG).json() == []
    assert http.get(f"{AGENT}/api/threads/{out['thread_id']}/checks").json()["all_ok"] is True


def test_agent_restart_while_waiting_for_approval(tmp_path):
    """The agent service is down when the manager approves: the webhook cannot be delivered. After a restart the
    paused run must still finish (the checkpoint is durable; something must notice the decision)."""
    data = tmp_path / "data"
    procs = start(data, "scripted", PORTS)
    try:
        t = first_tenant()
        out = http.post(f"{AGENT}/api/chat", json={"tenant_id": t["id"], "text": "热水器坏了"}).json()
        assert out["status"] == "waiting_approval"
        agent_proc = procs[1]
        agent_proc.terminate()
        agent_proc.wait(timeout=10)
        http.post(f"{BACKEND}/api/approvals/{out['approval_id']}/decision", json={"decision": "approve"}, headers=MG)
        wait_for(lambda: (http.get(f"{BACKEND}/api/approvals/{out['approval_id']}", headers=MG).json()["callback"]
                          or "").startswith("failed"), timeout=30)
        stop(procs)
        procs = start(data, "scripted", PORTS)
        wait_for(lambda: http.get(f"{AGENT}/api/threads/{out['thread_id']}").json()["status"] == "done", timeout=30)
        assert len(http.get(f"{BACKEND}/api/work-orders", headers=MG).json()) == 1
        assert http.get(f"{AGENT}/api/threads/{out['thread_id']}/checks").json()["all_ok"] is True
    finally:
        stop(procs)


def test_many_tenants_at_once(stack):
    """Eight requests in parallel: every run finishes, each gets its own order, the checks pass for all."""
    from concurrent.futures import ThreadPoolExecutor

    tenants = http.get(f"{BACKEND}/api/demo/tenants").json()[:8]
    texts = ["厨房下水堵了", "门锁坏了进不了门", "家里跳闸了", "卫生间漏水了"]
    with ThreadPoolExecutor(8) as pool:
        outs = list(pool.map(lambda i: http.post(f"{AGENT}/api/chat", json={
            "tenant_id": tenants[i]["id"], "text": texts[i % len(texts)]}).json(), range(len(tenants))))
    assert [o["status"] for o in outs] == ["done"] * len(tenants), outs
    orders = http.get(f"{BACKEND}/api/work-orders", headers=MG).json()
    assert len(orders) == len(tenants) and len({o["id"] for o in orders}) == len(tenants)
    for o in outs:
        assert http.get(f"{AGENT}/api/threads/{o['thread_id']}/checks").json()["all_ok"] is True


def test_agent_crash_mid_run_resumes_from_checkpoint(tmp_path):
    """The agent process dies while a run is in flight (between model calls). After a restart the run must finish
    from its last checkpoint without a second work order."""
    import threading

    data = tmp_path / "data"
    procs = start(data, "scripted", PORTS)
    try:
        t = first_tenant()
        http.post(f"{MODEL}/v1/_mode", json={"mode": "slow:2"})
        threading.Thread(target=lambda: _post_quietly(f"{AGENT}/api/chat",
                                                       {"tenant_id": t["id"], "text": "厨房下水堵了"}),
                         daemon=True).start()
        tid = wait_for(lambda: (http.get(f"{AGENT}/api/threads").json() or [{}])[0].get("id"))
        time.sleep(4.5)  # two or three model calls in, still running
        assert http.get(f"{AGENT}/api/threads/{tid}").json()["status"] == "running"
        procs[1].kill()
        procs[1].wait(timeout=10)
        http.post(f"{MODEL}/v1/_mode", json={"mode": "normal"})
        stop(procs)
        procs = start(data, "scripted", PORTS)
        wait_for(lambda: http.get(f"{AGENT}/api/threads/{tid}").json()["status"] == "done", timeout=30)
        assert len(http.get(f"{BACKEND}/api/work-orders", headers=MG).json()) == 1
        assert http.get(f"{AGENT}/api/threads/{tid}/checks").json()["all_ok"] is True
    finally:
        stop(procs)


def _post_quietly(url, body):
    with contextlib.suppress(httpx.HTTPError):  # the agent was killed under this request
        http.post(url, json=body)


@pytest.mark.xfail(strict=True, reason="open: the tenant sends the same request twice and gets two work orders. The "
                   "rental world has no rule for a repeat request (merge it into the open order? ask?); left for a "
                   "product decision rather than invented here.")
def test_same_request_twice_gives_one_order(stack):
    t = first_tenant()
    for _ in range(2):
        http.post(f"{AGENT}/api/chat", json={"tenant_id": t["id"], "text": "厨房下水堵了"})
    assert len(http.get(f"{BACKEND}/api/work-orders", headers=MG).json()) == 1
