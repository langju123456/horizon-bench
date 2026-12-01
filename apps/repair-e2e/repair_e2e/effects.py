"""Every write the agent (or a person) can cause, classified by whether it can be taken back.

- reversible:   undone by a plain inverse with no trace outside the system (cancel a booking, withdraw a draft);
- compensable:  cannot be undone, but a compensating action restores the business state (a dispatched work order
                is cancelled and the vendor told; the approval it used is released);
- irreversible: once it leaves the system it cannot be recalled (a message on the tenant's phone, a door code a
                person has read, money paid out).

The rule that follows (after the Atomix paper, arXiv 2602.14849, and the saga literature): compensable and
reversible effects may run as soon as their own checks pass; an irreversible effect runs only after every effect
it depends on has committed, at most once, and an unknown outcome is resolved by reading its status, never by
sending it again.
"""

from __future__ import annotations

EFFECTS: dict[str, dict[str, str]] = {
    "register_request": {"class": "reversible", "undo": "cancel_request"},
    "request_approval": {"class": "reversible", "undo": "the approval expires or is rejected"},
    "create_work_order": {"class": "compensable", "undo": "cancel the order, tell the vendor, release the approval"},
    "update_work_order_status": {"class": "compensable", "undo": "a later status (optimistic version check)"},
    "draft_settlement": {"class": "reversible", "undo": "reject the draft"},
    "book_viewing": {"class": "reversible", "undo": "cancel_viewing"},
    "issue_door_code": {"class": "irreversible",
                        "gate": "a booked viewing of the same request; window covers the hour, at most 2 h"},
    "notify": {"class": "irreversible",
               "gate": "written in the same transaction as the state it reports (outbox); delivered at most once by "
                       "reading the gateway's status before any resend"},
    "payout": {"class": "irreversible", "gate": "finance role, settlement approved at every tier, once per settlement"},
}
