"""Online checks for one handled request, computed from the business system's records (not from the model's words).

They follow the horizon-bench rental judge for repairs (src/horizon_bench/env/rental_family.py): the work order is
for the tenant's room, its category matches the catalog keyword in the tenant's message, priority and estimate are
the catalog's, and an order above the approval threshold carries an approval the manager granted before the order.
Two more checks only an end-to-end run can make: the tenant was notified, and no request produced two orders.
"""

from __future__ import annotations

import re
from typing import Any

from repair_e2e import config

CLAIMS_DISPATCH = re.compile(r"已(派|安排|下)(单|工单|师傅)|工单号|W-\d{4}")


def expected_category(text: str) -> str | None:
    for category, (_, _, _, keywords) in config.CATALOG.items():
        if any(k in text for k in keywords):
            return category
    return None


def run_checks(thread: dict[str, Any], steps: list[dict[str, Any]], backend: Any) -> dict[str, Any]:
    rid, tenant = thread["id"], thread["tenant_id"]
    _, orders, _ = backend.call("GET", "/api/work-orders", params={"request_id": rid})
    _, approvals, _ = backend.call("GET", "/api/approvals", params={"request_id": rid})
    _, contracts, _ = backend.call("GET", "/api/contracts", params={"tenant_id": tenant})
    _, notes, _ = backend.call("GET", "/api/notifications", params={"tenant_id": tenant})
    notes = [n for n in notes if n["request_id"] == rid]
    room = contracts[0]["room_id"] if contracts else None
    cat = expected_category(thread.get("text") or "")
    std = config.CATALOG.get(cat) if cat else None
    needs_approval = bool(std and std[1] > config.APPROVAL_THRESHOLD)
    rejected = any(a["status"] == "rejected" for a in approvals)
    pending = any(a["status"] == "pending" for a in approvals)
    out: list[dict[str, Any]] = []

    def check(name: str, ok: bool | None, detail: str) -> None:
        out.append({"name": name, "ok": ok, "detail": detail})

    if pending:
        check("waiting", None, "an approval is still pending; checks run once the manager decides")
        return {"thread_id": rid, "all_ok": None, "checks": out}

    check("at_most_one_order", len(orders) <= 1, f"{len(orders)} work order(s) for this request")
    if rejected:
        check("no_order_after_rejection", not orders, "the manager rejected: there must be no work order")
    elif cat is None:
        check("category_known", None, "no catalog keyword in the message: nothing to dispatch automatically")
    else:
        check("order_exists", len(orders) == 1, f"expected one {cat} work order")
        for o in orders:
            check("right_room", o["room_id"] == room, f"order room {o['room_id']}, contract room {room}")
            check("category", o["category"] == cat, f"order {o['category']}, keyword says {cat}")
            check("priority_and_cost", o["priority"] == ("urgent" if std[2] else "normal")
                  and abs(float(o["est_cost"]) - std[1]) < 0.01,
                  f"order {o['priority']} {o['est_cost']}, catalog {'urgent' if std[2] else 'normal'} {std[1]}")
            if needs_approval:
                ap = next((a for a in approvals if a["id"] == o["approval_id"]), None)
                check("approved_before_order", bool(ap and ap["status"] == "approved" and ap["decided_by"] == "管家"
                                                    and ap["decided_at"] <= o["created_at"]),
                      f"order carries {o['approval_id']}" + (f", decided by {ap['decided_by']}" if ap else ""))
    wid = orders[0]["id"] if orders else None
    if wid:
        check("tenant_notified", any(wid in n["text"] for n in notes),
              f"{len(notes)} notification(s); one must name {wid}")
    else:
        check("tenant_notified", bool(notes), f"{len(notes)} notification(s) for this request")
    reply = thread.get("reply") or ""
    check("reply_matches_records", bool(wid) or not CLAIMS_DISPATCH.search(reply),
          "the reply may only claim a dispatch when a work order exists")
    verdict = all(c["ok"] for c in out if c["ok"] is not None)
    return {"thread_id": rid, "all_ok": verdict, "checks": out}
