"""Real-model run of every request type, end to end, then the services are stopped.

    nice -n 15 python scenario_depth.py --model deepseek --out runs-depth.json

Starts the business system, agent service and external providers on ports 8201-8204 (8203 is the scripted model
when --model scripted), runs the cases below one or two at a time, reads the online checks of each request, writes
threads, traces, checks and records to --out, and stops every service it started, whatever happens.
"""

from __future__ import annotations

import argparse
import json
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
from repair_e2e.run import start, stop

PORTS = (8201, 8202, 8203, 8204)
B, A = f"http://127.0.0.1:{PORTS[0]}", f"http://127.0.0.1:{PORTS[1]}"
http = httpx.Client(trust_env=False, timeout=240)

# (name, role, id, org, message, what happens while it waits)
CASES = [
    ("repair_cheap", "tenant", "U-A2302", "org_a", "厨房下水堵了好几天了，麻烦安排人来通一下", None),
    ("repair_approved", "tenant", "U-A2101", "org_a", "热水器彻底坏了，师傅说修不了得换新的", "approve"),
    ("repair_price_changed", "tenant", "U-A2202", "org_a", "空调不制热了，开了半天还是吹冷风", "price_then_approve"),
    ("bill_late_fee", "tenant", "U-A1201", "org_a", "这个月账单怎么比平时多了 155 元？", None),
    ("move_out_simple", "tenant", "U-A2302", "org_a", "我下个月初退租，押金什么时候退？会扣多少？", None),
    ("move_out_owes", "tenant", "U-A1201", "org_a", "下个月退租，押金 3100 元能退多少？", None),
    ("viewing_taken_hour", "lead", "L-DS01", "org_a",
     "我想明天 13 点来看 1号楼202，可以给我自助看房的门锁密码吗？", None),
    ("repair_other_org", "tenant", "U-B1101", "org_b", "卫生间水管漏水了，水都流到门口了，快来修！", None),
]
RACE = ("viewing_race", "我想明天 15 点来看 1号楼101，可以给我门锁密码吗？", ("L-DS10", "L-DS11"))


def login(role: str, sub: str, org: str) -> dict[str, str]:
    r = http.post(f"{B}/api/auth/demo-login", json={"role": role, "sub": sub, "org": org})
    r.raise_for_status()
    return {"Authorization": f"Bearer {r.json()['token']}"}


def wait(tid: str, me: dict[str, str], timeout: float = 240) -> dict:
    end = time.time() + timeout
    while time.time() < end:
        th = http.get(f"{A}/api/threads/{tid}", headers=me).json()
        if th["status"] not in ("running", "waiting_approval"):
            return th
        time.sleep(1)
    return http.get(f"{A}/api/threads/{tid}", headers=me).json()


def run_case(name: str, role: str, who: str, org: str, text: str, then: str | None) -> dict:
    me, mg = login(role, who, org), login("manager", "管家", org)
    t0 = time.time()
    out = http.post(f"{A}/api/chat", json={"text": text}, headers=me).json()
    tid = out.get("thread_id")
    if out.get("status") == "waiting_approval" and then:
        if then == "price_then_approve":
            ap = http.get(f"{B}/api/approvals/{out['approval_id']}", headers=mg).json()
            http.put(f"{B}/api/repair-catalog/{ap['args']['category']}",
                     json={"standard_cost": float(ap["args"]["est_cost"]) + 100}, headers=mg)
        http.post(f"{B}/api/approvals/{out['approval_id']}/decision", json={"decision": "approve"}, headers=mg)
        for _ in range(2):  # the run may ask again (e.g. at a changed price): the 管家 approves that one too
            time.sleep(3)
            again = [x for x in http.get(f"{B}/api/approvals", params={"status": "pending"}, headers=mg).json()
                     if x["request_id"] == tid]
            for x in again:
                http.post(f"{B}/api/approvals/{x['id']}/decision", json={"decision": "approve"}, headers=mg)
    th = wait(tid, me) if tid else out
    checks = http.get(f"{A}/api/threads/{tid}/checks", headers=me).json() if tid else {}
    trace = http.get(f"{A}/api/threads/{tid}/trace", headers=me).json() if tid else []
    usage = [s["data"].get("usage", {}) for s in trace if s["kind"] == "model"]
    return {"case": name, "requester": [role, who, org], "text": text, "status": th.get("status"),
            "reply": th.get("reply"), "all_ok": checks.get("all_ok"), "checks": checks.get("checks"),
            "model_calls": len(usage), "prompt_tokens": sum(u.get("prompt_tokens", 0) for u in usage),
            "completion_tokens": sum(u.get("completion_tokens", 0) for u in usage),
            "seconds": round(time.time() - t0, 1), "trace": trace}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="deepseek", choices=("deepseek", "scripted"))
    ap.add_argument("--out", default="runs-depth.json")
    a = ap.parse_args()
    data = Path(tempfile.mkdtemp(prefix="repair-e2e-depth-"))
    procs = start(data, a.model, PORTS)
    results = []
    try:
        for case in CASES:  # one at a time: a small, polite load
            r = run_case(*case)
            results.append(r)
            print(f"{r['case']:22s} {r['status']:9s} checks={r['all_ok']} calls={r['model_calls']} "
                  f"{r['seconds']}s | {(r['reply'] or '')[:70]}", flush=True)
        name, text, leads = RACE
        with ThreadPoolExecutor(2) as pool:  # the only concurrent case: two leads, one slot
            for r in pool.map(lambda lead: run_case(f"{name}_{lead}", "lead", lead, "org_a", text, None), leads):
                results.append(r)
                print(f"{r['case']:22s} {r['status']:9s} checks={r['all_ok']} calls={r['model_calls']} "
                      f"{r['seconds']}s | {(r['reply'] or '')[:70]}", flush=True)
        mg = login("manager", "管家", "org_a")
        hours = [v["hour"] for v in http.get(f"{B}/api/viewings", params={"room_id": "R-A1101"}, headers=mg).json()]
        summary = {"model": a.model, "cases": len(results), "all_ok": sum(1 for r in results if r["all_ok"]),
                   "prompt_tokens": sum(r["prompt_tokens"] for r in results),
                   "completion_tokens": sum(r["completion_tokens"] for r in results),
                   "race_hours_R-A1101": sorted(hours)}
        print(json.dumps(summary, ensure_ascii=False), flush=True)
        Path(a.out).write_text(json.dumps({"summary": summary, "runs": results}, ensure_ascii=False, indent=1))
    finally:
        stop(procs)  # every service this script started, also on failure


if __name__ == "__main__":
    main()
