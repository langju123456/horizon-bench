"""Seed rows for the business system, taken from the horizon-bench rental world (one organisation's leases)."""

from __future__ import annotations

from typing import Any

from horizon_bench.env.rental_world import OWN_ORG, RentalWorld


def seed_rows(seed: int = 0) -> dict[str, list[dict[str, Any]]]:
    """Rooms, tenants and active contracts of the agent's own organisation in rental world `seed`."""
    world = RentalWorld(seed, horizon=60)
    own = lambda table: [r for r in table.values() if r["org"] == OWN_ORG]  # noqa: E731
    return {"rooms": own(world.rooms), "tenants": own(world.tenants), "contracts": own(world.contracts)}
