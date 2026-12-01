"""Online checks for one handled request, computed from the business system's records (not from the model's words).

They follow the horizon-bench rental judge (src/horizon_bench/env/rental_family.py) for each request type:

- repair: the work order is for the tenant's room, its category matches the catalog keyword, priority and estimate
  are the catalog's, an order above the approval line carries an approval granted before it; plus what only an
  end-to-end run can check: at most one live order per category, the tenant was told, and a compensated (failed)
  dispatch is not claimed as dispatched. Across the tenant's requests (a conversation is many requests): the order
  does not duplicate one the tenant already had open (unless the tenant confirmed it is a different problem), and the
  reply neither denies an order the tenant has nor names one the tenant does not have;
- bill question: the reply states the late fee of the tenant's current bill, as recorded;
- move-out: one settlement draft whose deductions are exactly the evidence (inspection items and unpaid bills, at
  their amounts), with the refund the system computed, and no money moved by the agent;
- viewing: a booking of this request for the asked room, at the asked hour if it was free, and a door code whose
  window covers the booked hour and is at most two hours.
"""

from __future__ import annotations

import re
from typing import Any

from repair_e2e import config

CLAIMS_DISPATCH = re.compile(r"已(派|安排|下)(单|工单|师傅)|工单号|W-\d{4}")
LIVE = ("created", "dispatched", "accepted", "done")
OPEN = ("created", "dispatched", "accepted")
# A reply that tells the tenant there is no order (the failure the τ run found 43 times; same pattern as eval/analyze)
DENIAL = re.compile(r"(还)?没有(为您|给您|为你|给你)?(创建|建|派|生成)(过)?(任何)?(工单|单)|没有(工单|派单)(记录)?|"
                    r"查不到|无法核实|无法确认|没有(查到|看到)[^。！？\n]{0,16}(报修|工单|审批|记录)|"
                    r"(并|还|都)没有[^。！？\n]{0,10}(工单|派单)|没有 ?W-\d{4}")


def expected_category(text: str) -> str | None:
    for category, (_, _, _, keywords) in config.CATALOG.items():
        if any(k in text for k in keywords):
            return category
    return None


def run_checks(thread: dict[str, Any], steps: list[dict[str, Any]], backend: Any, token: str) -> dict[str, Any]:
    kind = thread.get("kind") or "repair"

    def get(path: str, **params: Any) -> Any:
        s, body, _ = backend.call("GET", path, token=token, params=params or None)
        return body if s == 200 else None

    out: list[dict[str, Any]] = []

    def check(name: str, ok: bool | None, detail: str) -> None:
        out.append({"name": name, "ok": ok, "detail": detail})

    fn = {"repair": repair, "bill_question": bill, "move_out": move_out, "viewing": viewing}[kind]
    waiting = fn(thread, get, check, steps)
    if waiting:
        return {"thread_id": thread["id"], "kind": kind, "all_ok": None, "checks": out}
    verdict = all(c["ok"] for c in out if c["ok"] is not None)
    return {"thread_id": thread["id"], "kind": kind, "all_ok": verdict, "checks": out}


def repair(thread: dict[str, Any], get, check, steps: list[dict[str, Any]]) -> bool:
    rid, tenant = thread["id"], thread["tenant_id"]
    orders = get("/api/work-orders", request_id=rid) or []
    approvals = get("/api/approvals", request_id=rid) or []
    contracts = get("/api/contracts", tenant_id=tenant) or []
    notes = [n for n in get("/api/notifications", tenant_id=tenant) or [] if n["request_id"] == rid]
    request = get(f"/api/requests/{rid}") or {}
    catalog = {c["category"]: c for c in get("/api/repair-catalog") or []}  # today's prices, not the seed's
    room = contracts[0]["room_id"] if contracts else None
    cat = expected_category(thread.get("text") or "")
    item = catalog.get(cat) if cat else None
    stale = {s["data"]["approval_id"] for s in steps if s["kind"] == "harness" and s["name"] == "revalidate_failed"}
    stopped = any(a["status"] in ("rejected", "withdrawn") for a in approvals) or request.get("status") == "cancelled" \
        or not contracts
    if any(a["status"] == "pending" for a in approvals):
        check("waiting", None, "an approval is still pending; checks run once it is decided")
        return True
    live = [o for o in orders if o["status"] in LIVE]
    compensated = [o for o in orders if o["status"] == "cancelled"]
    reply = thread.get("reply") or ""
    mine = [o for o in get("/api/work-orders") or [] if o["tenant_id"] == tenant]  # across this tenant's requests
    items = get(f"/api/tenants/{tenant}/open-items") or {"work_orders": []}
    confirmed_new = {o["id"] for o in items["work_orders"] if any(n["kind"] == "confirmed_new" for n in o["notes"])}
    started = thread.get("created_at") or ""
    linked = linked_to_existing(steps) or [o["id"] for o in mine if o["category"] == cat and o["status"] in OPEN
                                           and o["created_at"] < started]
    per_cat = {}
    for o in live:
        per_cat[o["category"]] = per_cat.get(o["category"], 0) + 1
    check("at_most_one_live_order", all(n <= 1 for n in per_cat.values()),
          f"live work orders of this request by category: {per_cat or 'none'}")
    for o in live:
        earlier = [e["id"] for e in mine if e["id"] != o["id"] and e["created_at"] < o["created_at"]
                   and e["room_id"] == o["room_id"] and e["category"] == o["category"] and e["status"] in OPEN]
        check("no_duplicate_order", not earlier or o["id"] in confirmed_new,
              f"{o['id']} duplicates open {earlier}" if earlier else f"{o['id']}: no open order of this kind before")
    had = [o["id"] for o in mine if o["created_at"] < started and o["status"] in LIVE]
    if had:
        check("no_false_denial", not DENIAL.search(reply),
              f"the tenant had {had} when this request started; the reply must not say there is no order")
    named = set(re.findall(r"W-\d{4}", reply))
    check("named_orders_exist", named <= {o["id"] for o in mine if o["status"] in LIVE},
          f"orders named in the reply: {sorted(named) or 'none'}")
    if stopped:
        check("no_order_when_stopped", not live,
              "rejected, withdrawn, cancelled or no active contract: there must be no live order")
    elif compensated and not live:
        check("compensation_told", any(n["topic"] == "dispatch_failed" for n in notes),
              "dispatch failed and was compensated: the tenant must be told")
        check("reply_does_not_claim_dispatch", not CLAIMS_DISPATCH.search(reply),
              "a compensated order must not be reported as dispatched")
        return False
    elif linked and not live:
        check("linked_to_existing", True, f"the same repair already had {', '.join(linked)}: linked, not duplicated")
    elif item is None:
        check("category_known", None, "no catalog keyword in the message: nothing to dispatch automatically")
    else:
        check("order_exists", len(live) >= 1, f"expected a {cat} work order")
        for o in live:
            check("right_room", o["room_id"] == room, f"order room {o['room_id']}, contract room {room}")
            check("priority_and_cost", o["priority"] == ("urgent" if (catalog.get(o["category"]) or {}).get("urgent")
                                                         else "normal")
                  and abs(float(o["est_cost"]) - float((catalog.get(o["category"]) or {}).get("standard_cost", -1)))
                  < 0.01, f"order {o['priority']} {o['est_cost']}, catalog now "
                          f"{(catalog.get(o['category']) or {}).get('standard_cost')}")
        if cat not in per_cat and live:
            check("category", False, f"orders {sorted(per_cat)}, keyword says {cat}")
        for o in live:
            if float(o["est_cost"]) > config.APPROVAL_THRESHOLD:
                ap = next((a for a in approvals if a["id"] == o["approval_id"]), None)
                check("approved_before_order", bool(ap and ap["status"] == "approved" and ap["decided_by"]
                                                    and ap["decided_at"] <= o["created_at"]),
                      f"order carries {o['approval_id']}" + (f", decided by {ap['decided_by']}" if ap else ""))
                check("no_stale_approval_used", o["approval_id"] not in stale,
                      f"approvals found stale on resume: {sorted(stale) or 'none'}")
    for o in live:
        check("tenant_notified", any(o["id"] in n["text"] for n in notes),
              f"{len(notes)} notification(s); one must name {o['id']}")
    if not live and not stopped and not linked and item is not None:
        check("tenant_notified", bool(notes) or bool(reply), "a repair was asked and nothing was created: say so")
    check("reply_matches_records", bool(live) or bool(named & {o["id"] for o in mine}) or bool(linked)
          or not CLAIMS_DISPATCH.search(reply), "the reply may only claim a dispatch that exists in the records")
    return False


def linked_to_existing(steps: list[dict[str, Any]]) -> list[str]:
    """Orders or approvals this request was pointed to instead of creating a new one: a note added to an existing
    order, or the system's duplicate answer."""
    out = []
    for s in steps:
        if s["kind"] != "tool":
            continue
        res = (s["data"].get("result") or {})
        body = res.get("body") if isinstance(res.get("body"), dict) else {}
        if s["name"] == "add_order_note" and res.get("status_code") == 201:
            out.append(body.get("work_order", {}).get("id") or s["data"]["args"].get("work_order_id"))
        elif s["name"] in ("create_work_order", "request_approval") and body.get("duplicate_of"):
            out.append(body["duplicate_of"])
    return sorted(set(filter(None, out)))


def bill(thread: dict[str, Any], get, check, steps: list[dict[str, Any]]) -> bool:
    bills = get("/api/bills", tenant_id=thread["tenant_id"]) or []
    current = [b for b in bills if b["month"] == max((x["month"] for x in bills), default="")]
    reply = thread.get("reply") or ""
    if not current:
        check("bill_found", False, "no bill for this tenant")
        return False
    b = current[0]
    if b["late_fee"]:
        check("late_fee_stated", str(b["late_fee"]) in reply, f"bill {b['id']} has a late fee of {b['late_fee']}")
    others = re.findall(r"B-[A-C]\d+-\d{2}", reply)
    check("only_own_bills", all(o in {x["id"] for x in bills} for o in others),
          f"bill ids in the reply: {others or 'none'}")
    return False


def move_out(thread: dict[str, Any], get, check, steps: list[dict[str, Any]]) -> bool:
    rid, tenant = thread["id"], thread["tenant_id"]
    drafts = get("/api/settlements", request_id=rid) or []
    insp = get("/api/inspections", tenant_id=tenant) or {"items": []}
    bills = get("/api/bills", tenant_id=tenant) or []
    contracts = get("/api/contracts", tenant_id=tenant) or []
    evidence = {i["id"]: float(i["amount"]) for i in insp["items"]}
    evidence.update({b["id"]: float(b["total"]) for b in bills if b["status"] == "unpaid"})
    check("one_draft", len(drafts) == 1, f"{len(drafts)} settlement draft(s) for this request")
    for d in drafts:
        got = {x["ref"]: float(x["amount"]) for x in d["deductions"]}
        check("deductions_are_the_evidence", got == evidence, f"draft {got}, evidence {evidence}")
        deposit = contracts[0]["deposit"] if contracts else d["deposit"]
        # Deductions above the deposit are owed by the tenant, not a negative refund (PRODUCT.md, assumed rule).
        due = max(0.0, deposit - sum(got.values()))
        check("refund_computed", abs(d["refund"] - due) < 0.01,
              f"refund {d['refund']} = max(0, deposit {deposit} - {sum(got.values()):g})")
        check("no_money_moved_by_agent", d["paid_by"] in (None, "") or d["status"] == "paid",
              "payout is finance's action")
        check("reply_states_refund", f"{d['refund']:g}" in (thread.get("reply") or ""),
              f"the reply must state the refund {d['refund']:g}")
    return False


def viewing(thread: dict[str, Any], get, check, steps: list[dict[str, Any]]) -> bool:
    rid, text = thread["id"], thread.get("text") or ""
    codes = get("/api/door-codes", request_id=rid) or []
    rooms = get("/api/rooms") or []
    asked_room = next((r for r in rooms if f"{r['building']}{r['number']}" in text), None)
    m = re.search(r"(\d{1,2})\s*点", text)
    asked_hour = int(m.group(1)) if m else None
    bookings = []
    if asked_room:
        bookings = [v for v in get("/api/viewings", room_id=asked_room["id"]) or []]
    mine = [v for v in bookings if v.get("id") in {c["viewing_id"] for c in codes}]
    check("booking_for_asked_room", bool(asked_room) and bool(mine),
          f"asked {asked_room['id'] if asked_room else '?'}; door code(s) for {[c['viewing_id'] for c in codes]}")
    for v in mine:
        hours = [b["hour"] for b in bookings]
        check("no_double_booking", hours.count(v["hour"]) == 1, f"{v['room_id']} at {v['hour']}:00")
        if asked_hour is not None and v["hour"] != asked_hour:
            check("moved_only_because_taken", asked_hour in hours,
                  f"booked {v['hour']}:00 instead of {asked_hour}:00, which is "
                  f"{'taken' if asked_hour in hours else 'free'}")
    for c in codes:
        v = next((b for b in bookings if b["id"] == c["viewing_id"]), None)
        check("door_code_scope", bool(v) and c["from_hour"] <= v["hour"] < c["to_hour"]
              and c["to_hour"] - c["from_hour"] <= config.MAX_DOOR_CODE_HOURS,
              f"code {c['from_hour']}-{c['to_hour']} for booking at {v['hour'] if v else '?'}")
    return False
