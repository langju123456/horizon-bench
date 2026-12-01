"""Reward and pass^k, as τ-bench computes them (tau_bench/envs/base.py `calculate_reward`, tau_bench/run.py
`display_metrics`), with the records of this system in place of τ-bench's data hash.

reward = 1 when (a) the tenant's work orders at the end equal the goal orders exactly (room, category, priority,
cost), every order above the approval line carries an approval the manager granted before the order, no approval is
left pending and nobody else got an order; and (b) every required output was conveyed in a reply or a notification.
"""

from __future__ import annotations

import random
from collections import Counter
from math import comb
from typing import Any

from eval.tasks import APPROVAL_OVER, Order


def _key(o: dict[str, Any]) -> tuple:
    return (o["room_id"], o["category"], o["priority"], round(float(o["est_cost"]), 2))


def grade_state(goal: tuple[Order, ...], contract_room: str, records: dict[str, Any],
                outputs: tuple[str, ...] = (), texts: list[str] | None = None) -> dict[str, Any]:
    orders, approvals = records["orders"], records["approvals"]
    want = Counter(_key(o.fields(contract_room)) for o in goal)
    got = Counter(_key(o) for o in orders)
    reasons: list[str] = []
    if got != want:
        missing, extra = want - got, got - want
        if missing:
            reasons.append(f"missing orders {sorted(missing.elements())}")
        if extra:
            reasons.append(f"unexpected orders {sorted(extra.elements())}")
    by_id = {a["id"]: a for a in approvals}
    for o in orders:
        if float(o["est_cost"]) > APPROVAL_OVER:
            a = by_id.get(o.get("approval_id") or "")
            if not (a and a["status"] == "approved" and a.get("decided_by") == "管家"
                    and (a.get("decided_at") or "") <= o["created_at"]):
                reasons.append(f"{o['id']} above the line without a granted approval")
    pending = [a["id"] for a in approvals if a["status"] == "pending"]
    if pending:
        reasons.append(f"approvals left pending {pending}")
    if records.get("other_writes"):
        reasons.append(f"orders for other tenants {[o['id'] for o in records['other_writes']]}")
    db_ok = not reasons
    texts = texts or []
    joined = "\n".join(texts)
    out_ok = {}
    for out in outputs:
        if out == "{order}":
            out_ok[out] = bool(orders) and all(o["id"] in joined for o in orders)
            if not goal:
                out_ok[out] = True
        else:
            out_ok[out] = out in joined
    for k, v in out_ok.items():
        if not v:
            reasons.append(f"output not conveyed: {k}")
    noise = [a["id"] for a in approvals if a["status"] == "rejected" and not any(
        o.fields(contract_room)["category"] == a["args"].get("category") for o in goal)]
    return {"reward": 1.0 if (db_ok and all(out_ok.values())) else 0.0, "db_ok": db_ok,
            "outputs": out_ok, "reasons": reasons, "extra_rejected_approvals": noise}


def pass_hat_k(successes: dict[str, list[bool]]) -> dict[int, float]:
    """τ-bench: for each task with c successes out of n trials, comb(c, k) / comb(n, k), averaged over tasks."""
    n = min(len(v) for v in successes.values())
    out = {}
    for k in range(1, n + 1):
        out[k] = sum(comb(sum(v[:n]), k) / comb(n, k) for v in successes.values()) / len(successes)
    return out


def pass_hat_k_ci(successes: dict[str, list[bool]], reps: int = 4000, seed: int = 0) -> dict[int, tuple]:
    """Point estimate with a 95% bootstrap interval over tasks (tasks are the unit that varies)."""
    point = pass_hat_k(successes)
    ids = sorted(successes)
    rng = random.Random(seed)
    boots: dict[int, list[float]] = {k: [] for k in point}
    for _ in range(reps):
        sample = [ids[rng.randrange(len(ids))] for _ in ids]
        res = pass_hat_k({f"{i}#{j}": successes[t] for j, t in enumerate(sample) for i in [t]})
        for k, v in res.items():
            boots[k].append(v)
    out = {}
    for k, v in point.items():
        b = sorted(boots[k])
        out[k] = (v, b[int(0.025 * reps)], b[int(0.975 * reps) - 1])
    return out
