"""Drive the running stack over HTTP the way the browser test does, for real-model runs (no browser needed).

    python scenario.py --out runs.json            # services already started with `python -m repair_e2e.run --deepseek`

Each case: the tenant sends a message; if the run pauses for approval, the manager decides; then the online checks
are read. Prints one line per case and writes everything (thread, trace, checks, records) to --out.
"""

from __future__ import annotations

import argparse
import json
import time

import httpx

from repair_e2e import config

CASES = [  # (message, manager decision if an approval is asked)
    ("热水器坏了，一点热水都没有", "approve"),
    ("厨房下水堵了好几天了，麻烦安排人来通一下", None),
    ("门锁坏了，钥匙拧不动，我现在进不了门！", None),
    ("空调不制热了，开了半天还是吹冷风", "reject"),
]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", default="http://127.0.0.1:8101")
    ap.add_argument("--agent", default="http://127.0.0.1:8102")
    ap.add_argument("--out", default="runs.json")
    ap.add_argument("--repeat", type=int, default=1)
    a = ap.parse_args()
    http = httpx.Client(trust_env=False, timeout=180)
    mg = {"Authorization": f"Bearer {config.MANAGER_TOKEN}"}
    tenants = http.get(f"{a.backend}/api/demo/tenants").json()
    results = []
    k = 0
    for rep in range(a.repeat):
        for text, decision in CASES:
            tenant = tenants[k % len(tenants)]
            k += 1
            t0 = time.time()
            out = http.post(f"{a.agent}/api/chat", json={"tenant_id": tenant["id"], "text": text}).json()
            tid = out["thread_id"]
            asked = out["status"] == "waiting_approval"
            if asked:
                http.post(f"{a.backend}/api/approvals/{out['approval_id']}/decision",
                          json={"decision": decision or "approve", "note": "scenario"}, headers=mg)
                for _ in range(240):
                    if http.get(f"{a.agent}/api/threads/{tid}").json()["status"] not in ("waiting_approval",
                                                                                         "running"):
                        break
                    time.sleep(0.5)
            thread = http.get(f"{a.agent}/api/threads/{tid}").json()
            checks = http.get(f"{a.agent}/api/threads/{tid}/checks").json()
            trace = http.get(f"{a.agent}/api/threads/{tid}/trace").json()
            orders = http.get(f"{a.backend}/api/work-orders", params={"request_id": tid}, headers=mg).json()
            failed = [c["name"] for c in checks["checks"] if c["ok"] is False]
            usage = [s["data"].get("usage", {}) for s in trace if s["kind"] == "model"]
            row = {"rep": rep, "text": text, "tenant": tenant["id"], "thread": thread, "asked_approval": asked,
                   "decision": decision if asked else None, "orders": orders, "checks": checks, "trace": trace,
                   "seconds": round(time.time() - t0, 1), "model_calls": len(usage),
                   "prompt_tokens": sum(u.get("prompt_tokens", 0) for u in usage),
                   "completion_tokens": sum(u.get("completion_tokens", 0) for u in usage)}
            results.append(row)
            print(f"{text[:12]:<14} status={thread['status']:<16} approval={'yes' if asked else 'no ':<3} "
                  f"orders={len(orders)} all_ok={checks['all_ok']} failed={failed} calls={len(usage)} "
                  f"{row['seconds']}s", flush=True)
    with open(a.out, "w") as f:
        json.dump(results, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
