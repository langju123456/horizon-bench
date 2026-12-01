"""Seed rows for the business system, taken from the horizon-bench rental world (all three organisations).

Rooms, tenants, contracts, bills, move-out inspections and the viewings already booked come from the world as they
are. Repair workers are not in the world (ASSUMED): each organisation gets two, so a work order can be assigned and
closed.
"""

from __future__ import annotations

from typing import Any

from horizon_bench.env.rental_world import ORG_LETTER, ORGS, RentalWorld


def seed_rows(seed: int = 0) -> dict[str, list[dict[str, Any]]]:
    world = RentalWorld(seed, horizon=60)
    viewings = [v for v in world.s.viewings if v["id"].startswith("V-pre-")]
    workers = [{"id": f"WK-{ORG_LETTER[org]}{k}", "org": org, "name": f"{'张王'[k - 1]}师傅"}
               for org in ORGS for k in (1, 2)]
    return {"rooms": list(world.rooms.values()), "tenants": list(world.tenants.values()),
            "contracts": list(world.contracts.values()), "bills": list(world.bills.values()),
            "inspections": list(world.inspections.values()), "viewings": viewings, "workers": workers}
