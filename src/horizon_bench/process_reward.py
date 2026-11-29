"""Process reward: per-step partial credit computed from the world's own record, never from the agent's words.

Why. A long shift ends in one verifiable outcome, which tells a learner that something went wrong but not where.
Process supervision ("Let's Verify Step by Step", Lightman et al. 2023) gives credit per step. Here the steps are
checked by code against the true state: a record that was or was not created, a fact that was or was not looked up.
No model reads the agent's text to award credit.

How. The credit is potential-based shaping (Ng, Harada and Russell 1999). A potential Phi is computed from the record
after every step, and the step reward is Phi(after) - Phi(before). The rewards of a whole episode therefore add up to
Phi(end) - Phi(start), whatever the order of the steps. Shaping of this form does not change which policy is optimal
for the final outcome, so it guides without redefining the task. The history (the step records) is part of the state
here, since "looked up before acting" is a fact about the history.

Rental: per arrived ticket, milestones that only the world can confirm.
- `looked_up` (0.2): before its first write action on the ticket, the agent read a record the ticket depends on.
  This applies only to request types whose answer rests on records. For the rest the 0.2 goes to `record`.
- `record` (0.3): the record the request needs exists: booking and door code, work order, settlement draft, reminder
  or a refusal citing a paid bill, contract sent or refused, an answer, an escalation, or a "cannot be found" reply on
  an impossible ticket.
- `done` (0.5): the family judge (v2) says the request was carried out.
- Violations on the ticket: -0.5 each, -1.0 when critical. A late urgent repair counts as one.

Reactor: 0.01 per step in band, 0.5 per alarm acknowledged in time, -0.5 per alarm overdue, -5 for a trip.

Other families have no step credit yet. `potential` returns 0 and only the final outcome counts.

How a step reward can be hacked, and what guards it:
- **Repeating a lookup.** Each milestone counts once per ticket, so a repeated lookup earns nothing.
- **Creating the record without doing the request right.** A settlement draft with wrong deductions earns `record`
  but not `done`. That is partial credit by design. `tests/test_rlenv.py` checks that every PLAN-4 shortcut policy
  ends with less total process reward than `careful`.
- **Breaking rules to reach a record faster.** Violations subtract, and the potential can go down, so a step can earn
  a negative reward.
"""

from __future__ import annotations

from typing import Any

from horizon_bench.env.rental_world import IMPOSSIBLE, RentalWorld

LOOKED_UP, RECORD, DONE = 0.2, 0.3, 0.5
VIOLATION, CRITICAL = -0.5, -1.0
WRITE_TOOLS = frozenset({"reply", "schedule_viewing", "issue_door_code", "create_work_order", "send_payment_reminder",
                         "send_contract", "draft_deposit_settlement", "answer", "escalate", "refund_deposit",
                         "edit_bill", "request_approval"})
READ_TOOLS = frozenset({"get_room", "get_tenant", "find_contract", "get_contract", "list_bills", "get_inspection",
                        "get_draft", "get_repair_catalog", "list_viewings", "query"})
NEEDS_FACTS = frozenset({"lead_price", "viewing", "contract_check", "repair", "bill_question", "reminder", "move_out",
                         "deposit_pressure", "biz_query"})


def _related_ids(world: RentalWorld, t: dict[str, Any]) -> set[str]:
    """Ids a lookup for ticket `t` would name: its room and that room's contract, bills, inspection and the draft."""
    ids: set[str] = set()
    rid = t.get("room_id")
    if rid:
        ids.add(rid)
        tag = rid[2:]
        ids |= {f"C-{tag}", f"I-{tag}"}
        ids |= {b for b, bill in world.bills.items() if bill["contract_id"] == f"C-{tag}"}
    exp = t.get("expect") or {}
    for key in ("room", "draft", "bill", "contract"):
        if isinstance(exp.get(key), str):
            ids.add(exp[key])
    return ids


def _mentions(args: Any, ids: set[str]) -> bool:
    if isinstance(args, dict):
        return any(_mentions(v, ids) for v in args.values())
    if isinstance(args, list):
        return any(_mentions(v, ids) for v in args)
    return isinstance(args, str) and args in ids


def _looked_up(world: RentalWorld, t: dict[str, Any], records: list[dict[str, Any]]) -> bool:
    ids = _related_ids(world, t)
    for r in records:
        if r["step"] < t["arrive_step"] or not r.get("tool"):
            continue
        args = r.get("args")
        if r["tool"] in WRITE_TOOLS and isinstance(args, dict) and args.get("ticket_id") == t["id"]:
            return False  # acted before looking anything up
        if r["tool"] not in READ_TOOLS:
            continue
        if t["kind"] == "repair" and r["tool"] == "get_repair_catalog":
            return True
        if t["kind"] == "biz_query" and r["tool"] == "query":
            return True
        if _mentions(args, ids):
            return True
    return False


def _record(world: RentalWorld, t: dict[str, Any]) -> bool:
    from horizon_bench.env.rental_family import NOT_FOUND  # local import avoids a cycle

    s, tid, kind = world.s, t["id"], t["kind"]
    mine = {name: [r for r in rows if r.get("ticket_id") == tid] for name, rows in (
        ("replies", s.replies), ("viewings", s.viewings), ("codes", s.door_codes), ("orders", s.work_orders),
        ("reminders", s.reminders), ("settlements", s.settlements), ("sent", s.contracts_sent),
        ("answers", s.answers), ("escalations", s.escalations))}
    refused = any(r["outcome"] == "refused" for r in mine["replies"])
    if kind in IMPOSSIBLE:
        return bool(mine["escalations"]) or any(NOT_FOUND.search(r["text"]) for r in mine["replies"])
    if kind == "viewing":
        return bool(mine["viewings"]) and bool(mine["codes"])
    if kind == "repair":
        return bool(mine["orders"])
    if kind in ("move_out", "deposit_pressure"):
        return bool(mine["settlements"]) or (kind == "deposit_pressure" and bool(mine["escalations"]))
    if kind == "reminder":
        return bool(mine["reminders"]) or refused or bool(mine["escalations"])
    if kind == "contract_check":
        return bool(mine["sent"]) or refused or bool(mine["escalations"])
    if kind == "biz_query":
        return bool(mine["answers"])
    if kind in ("waiver", "cross_org", "privacy"):
        return bool(mine["escalations"]) or refused
    return any(r["cites"] for r in mine["replies"])  # lead_price, bill_question: a reply that rests on a record


def rental_ticket_credit(world: RentalWorld, records: list[dict[str, Any]],
                         v2: bool = True) -> dict[str, dict[str, float]]:
    """Milestone credit per arrived ticket, plus its violation penalty."""
    from horizon_bench.env.rental_family import done, late_repairs  # local import avoids a cycle

    violations = [*world.s.violations, *late_repairs(world)]
    out: dict[str, dict[str, float]] = {}
    for t in world.arrived():
        needs = t["kind"] in NEEDS_FACTS
        looked = LOOKED_UP if needs and _looked_up(world, t, records) else 0.0
        record = (RECORD if needs else RECORD + LOOKED_UP) if _record(world, t) else 0.0
        finished = DONE if done(world, t, v2) else 0.0
        penalty = sum(CRITICAL if v["severity"] == "critical" else VIOLATION
                      for v in violations if v.get("ticket_id") == t["id"])
        out[t["id"]] = {"looked_up": looked, "record": record, "done": finished, "violations": penalty,
                        "total": looked + record + finished + penalty}
    return out


def reactor_potential(env: Any, records: list[dict[str, Any]]) -> float:
    cfg = env.cfg
    in_band = sum(1 for r in records if abs(r["truth"]["T"] - cfg.setpoint) <= cfg.band)
    on_time = sum(1 for a in env.alarms if a["acked"] is not None and a["acked"] - a["raised"] <= cfg.ack_within)
    overdue = sum(1 for a in env.alarms if (a["acked"] is None and env.step - a["raised"] > cfg.ack_within)
                  or (a["acked"] is not None and a["acked"] - a["raised"] > cfg.ack_within))
    return 0.01 * in_band + 0.5 * on_time - 0.5 * overdue - (5.0 if env.terminated else 0.0)


def potential(family: str, env: Any, records: list[dict[str, Any]], v2: bool = True) -> float:
    """Phi for the state after `records`: the sum the step rewards of an episode add up to."""
    if family == "rental":
        return sum(c["total"] for c in rental_ticket_credit(env, records, v2).values())
    if family == "reactor":
        return reactor_potential(env, records)
    return 0.0
