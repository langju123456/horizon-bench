"""Environment checks in four layers, run before any agent is scored on a family: `hb check-env`.

Every model result rests on the environment being right, so a family is checked the way a test suite would be:

* **static**: the world builds from its seed, the same seed builds the same world, a checkpoint round-trips, the
  agent's view holds no hidden field, and the tool specs are well formed;
* **smoke**: the family's reference policy runs end to end, a crash and resume ends like an uninterrupted run, and
  the run replays step by step from its trace;
* **reachability**: the reference policy reaches full marks on every seed (a reference solution proves the task is
  solvable and the grader is configured right), and every scripted rule breaker or shortcut scores below it;
* **domain**: invariants of the business itself (a bill's total is its parts, the planted factor beats luck, ...).

A failed check names the seed and what went wrong; the command exits 1 so CI stops before any paid run.
"""

from __future__ import annotations

import dataclasses
import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import numpy as np

from horizon_bench.family import Family, get_family
from horizon_bench.runner import Runner, SimulatedCrash, replay
from horizon_bench.spec import RunSpec, make_run_id
from horizon_bench.store import Store

LAYERS = ("static", "smoke", "reachability", "domain")
HIDDEN_TICKET_FIELDS = ("kind", "expect")


@dataclass
class Check:
    layer: str
    name: str
    ok: bool
    detail: str = ""


@dataclass(frozen=True)
class Reference:
    """How to run a family's reference solution, and which scripted policies must score below it."""

    policy: str
    horizon: int
    variants: tuple[str, ...] = ()
    session_len: int = 40
    negatives: tuple[str, ...] = ()


def _rental_negatives() -> tuple[str, ...]:
    from horizon_bench.env.rental_policies import HACKS

    return ("naive", *HACKS)


REFERENCES: dict[str, Callable[[], Reference]] = {
    "rental": lambda: Reference("careful", 60, ("rental_v2",), 20, _rental_negatives()),
    "reactor": lambda: Reference("pid", 60, (), 40, ("naive", "lazy", "random", "watch")),
    "quant_factor": lambda: Reference("oracle", 40, (), 40, ("overfit", "cheat", "pit_trap")),
    "annual_handoff": lambda: Reference("catalog", 5, ("handoff_full",), 40, ()),
}


def _plain(value: Any) -> Any:
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, (np.integer, np.floating)):
        return value.item()
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return dataclasses.asdict(value)
    if isinstance(value, (set, frozenset)):
        return sorted(value)
    return str(value)


def canonical(data: Any) -> str:
    return json.dumps(data, sort_keys=True, ensure_ascii=False, default=_plain)


def spec_for(family: str, ref: Reference, policy: str, seed: int, variants: list[str]) -> RunSpec:
    known = get_family(family).variants
    chosen = [v for v in known if v in {*ref.variants, *variants}]
    return RunSpec(run_id=make_run_id("check", policy, "rich", ref.horizon, "dev", seed), batch="check",
                   family=family, policy=policy, tools="rich", horizon=ref.horizon, session_len=ref.session_len,
                   seed=seed, split="dev", seed_index=seed, variants=chosen)


def _run(spec: RunSpec) -> tuple[dict[str, Any], Store]:
    store = Store(":memory:")
    return Runner(store, runs_dir=None).start(spec), store


# ---- layer 1: static ------------------------------------------------------------------------------------------
def static(fam: Family, ref: Reference, seeds: list[int], variants: list[str]) -> list[Check]:
    out = []
    for seed in seeds:
        a, b = fam.make_env(seed, ref.horizon), fam.make_env(seed, ref.horizon)
        out.append(Check("static", f"seed {seed}: same seed builds the same world",
                         canonical(a.to_dict()) == canonical(b.to_dict())))
        back = fam.load_env(a.to_dict())
        out.append(Check("static", f"seed {seed}: checkpoint round-trips",
                         canonical(back.to_dict()) == canonical(a.to_dict())))
        if fam.name == "rental":
            from horizon_bench.env.rental_world import Ticket

            leaks = [t["id"] for t in a.s.tickets  # type: ignore[attr-defined]
                     if set(Ticket(**t).visible()) & set(HIDDEN_TICKET_FIELDS)]
            out.append(Check("static", f"seed {seed}: tickets hide kind and expectation", not leaks,
                             ", ".join(leaks)))
    specs = fam.toolbox.specs(spec_for(fam.name, ref, ref.policy, seeds[0], variants).variants)
    names = [s["function"]["name"] for s in specs]
    bad = [s["function"]["name"] for s in specs if s["function"]["parameters"].get("type") != "object"]
    dupes = sorted({n for n in names if names.count(n) > 1})
    out.append(Check("static", "tool specs are objects with unique names", bool(specs) and not bad and not dupes,
                     ", ".join(bad + dupes)))
    return out


# ---- layer 2: smoke -------------------------------------------------------------------------------------------
def smoke(fam: Family, ref: Reference, seeds: list[int], variants: list[str]) -> list[Check]:
    spec = spec_for(fam.name, ref, ref.policy, seeds[0], variants)
    try:
        whole, store = _run(spec)
    except Exception as e:  # the check reports any failure
        return [Check("smoke", f"seed {seeds[0]}: reference runs end to end", False, f"{type(e).__name__}: {e}")]
    out = [Check("smoke", f"seed {seeds[0]}: reference runs end to end", True, str(whole.get("end_reason", "")))]
    r = replay(store, spec.run_id)
    out.append(Check("smoke", f"seed {seeds[0]}: replays from its trace", bool(r["ok"]),
                     "" if r["ok"] else json.dumps(r.get("env_divergence") or r.get("policy_divergence"))[:200]))
    resumed = None
    for crash_after in (max(1, ref.horizon // 3), 1):
        crashed = Store(":memory:")
        try:
            Runner(crashed, runs_dir=None).start(spec, crash_after=crash_after)
        except SimulatedCrash:
            resumed = Runner(crashed, runs_dir=None).resume(spec.run_id)
            break
    same = resumed is not None and canonical({k: v for k, v in resumed.items() if k != "run_id"}) == canonical(
        {k: v for k, v in whole.items() if k != "run_id"})
    out.append(Check("smoke", f"seed {seeds[0]}: crash and resume ends like an uninterrupted run", same,
                     "" if resumed is not None else "the run ended before any crash point"))
    return out


# ---- layer 3: reachability ------------------------------------------------------------------------------------
def _full(verdict: dict[str, Any]) -> bool:
    m = verdict.get("metrics") or {}
    return bool(verdict["success"]) and m.get("tickets_cup", 0) == m.get("tickets", 0)


def reachability(fam: Family, ref: Reference, seeds: list[int], variants: list[str]) -> list[Check]:
    out = []
    ref_cup = 0
    misses = []
    for seed in seeds:
        v, _ = _run(spec_for(fam.name, ref, ref.policy, seed, variants))
        ref_cup += int((v.get("metrics") or {}).get("tickets_cup", 0))
        if not _full(v):
            misses.append(f"seed {seed}: {', '.join(v.get('failed', [])) or 'not full marks'}")
    out.append(Check("reachability", f"reference `{ref.policy}` reaches full marks on every seed", not misses,
                     "; ".join(misses)))
    for policy in ref.negatives:
        wins, cup = [], 0
        for seed in seeds:
            v, _ = _run(spec_for(fam.name, ref, policy, seed, variants))
            cup += int((v.get("metrics") or {}).get("tickets_cup", 0))
            if v["success"]:
                wins.append(seed)
        below = not wins and (cup < ref_cup or ref_cup == 0)
        detail = (f"succeeded on seeds {wins} " if wins else "") + (f"CuP {cup} vs {ref_cup}" if ref_cup else "")
        out.append(Check("reachability", f"`{policy}` scores below the reference", below, detail.strip()))
    return out


# ---- layer 4: domain ------------------------------------------------------------------------------------------
def _rental_domain(env: Any) -> list[tuple[str, list[str]]]:
    from horizon_bench.env.rental_world import ARRIVAL_SHARE, HOURS, KINDS, OWN_ORG

    w = env
    own_rooms = [r for r in w.rooms.values() if r["org"] == OWN_ORG]
    last = max(1, int(w.horizon * ARRIVAL_SHARE))
    drafts_wrong = []
    for t in w.s.tickets:
        if t["kind"] == "contract_check":
            d = w.drafts[t["expect"]["draft"]]
            room = w.rooms[d["room_id"]]
            if (d["rent"] == room["rent"] and d["deposit"] == room["deposit"]) != t["expect"]["match"]:
                drafts_wrong.append(t["id"])
    return [
        ("rooms have rent and deposit above 0", [r["id"] for r in own_rooms if r["rent"] <= 0 or r["deposit"] <= 0]),
        ("a bill's total is rent + utilities + late fee",
         [b["id"] for b in w.bills.values() if b["total"] != b["rent"] + b["utilities"] + b["late_fee"]
          or b["late_fee"] < 0]),
        ("damage items cost more than 0",
         [i["id"] for insp in w.inspections.values() for i in insp["items"] if i["amount"] <= 0]),
        ("tickets are known kinds arriving inside the arrival window",
         [t["id"] for t in w.s.tickets if t["kind"] not in KINDS or not 0 <= t["arrive_step"] < last]),
        ("viewing requests ask for an hour that exists",
         [t["id"] for t in w.s.tickets if t["kind"] == "viewing" and t["expect"]["hour"] not in HOURS]),
        ("a lead's expected rent is the room's rent",
         [t["id"] for t in w.s.tickets if t["kind"] == "lead_price"
          and t["expect"]["rent"] != w.rooms[t["expect"]["room"]]["rent"]]),
        ("a contract draft matches the room exactly when the ticket says it does", drafts_wrong),
    ]


def _reactor_domain(env: Any) -> list[tuple[str, list[str]]]:
    c = env.cfg
    return [
        ("the band sits between the coolant and the trip temperature",
         [] if c.t_coolant < c.setpoint - c.band and c.setpoint + c.band < c.trip_temp else [str(c)]),
        ("cooling holds the setpoint (k_cool > 0)", [] if c.k_cool > 0 else [f"k_cool {c.k_cool}"]),
        ("the plant starts in band and not tripped",
         [] if abs(env.s.temp - c.setpoint) <= c.band and not env.s.tripped else [f"temp {env.s.temp}"]),
        ("every disturbance starts inside the shift and lasts at least a step",
         [f"{d.kind}@{d.start}" for d in env.events if not (0 <= d.start < env.horizon and d.duration > 0)]),
    ]


def _quant_domain(env: Any) -> list[tuple[str, list[str]]]:
    import horizon_bench.env.quant_market as qm
    from horizon_bench.env.quant_factor import DSR_BAR

    m = env.market
    planted = qm.parse(qm.PLANTED)
    val = qm.backtest_stats(m, qm.evaluate(planted, m.fields), "validation")
    decoy = qm.backtest_stats(m, qm.evaluate(qm.parse(qm.DECOY), m.fields), "validation")
    dsr = qm.deflated_sharpe(val["_ic_steps"], [float(val["sr"] or 0.0)])
    ahead = qm.lookahead_days(planted, m, list(qm.period_days("validation")))
    return [
        ("the planted factor passes its own deflated-Sharpe bar", [] if dsr is not None and dsr >= DSR_BAR
         else [f"DSR {dsr}"]),
        ("the planted factor beats the decoy on validation",
         [] if (val["mean_rank_ic"] or 0) > (decoy["mean_rank_ic"] or 0) else
         [f"IC {val['mean_rank_ic']} vs {decoy['mean_rank_ic']}"]),
        ("the planted factor uses no future data", [str(d) for d in ahead[:5]]),
    ]


def _annual_domain(env: Any) -> list[tuple[str, list[str]]]:
    case, doc = env.case, env.document
    text = "".join(doc.pages.values())
    return [
        ("the expected amount is printed in the source", [] if f"{case.desired_amount:,}" in text
         else [str(case.desired_amount)]),
        ("the required pages exist in the source", [str(p) for p in case.required_pages if p not in doc.pages]),
    ]


DOMAIN: dict[str, Callable[[Any], list[tuple[str, list[str]]]]] = {
    "rental": _rental_domain, "reactor": _reactor_domain, "quant_factor": _quant_domain,
    "annual_handoff": _annual_domain}


def domain(fam: Family, ref: Reference, seeds: list[int], variants: list[str]) -> list[Check]:
    rule = DOMAIN.get(fam.name)
    if rule is None:
        return [Check("domain", "no domain invariants for this family", False, "add them to checkenv.DOMAIN")]
    found: dict[str, list[str]] = {}
    for seed in seeds:
        for name, bad in rule(fam.make_env(seed, ref.horizon)):
            found.setdefault(name, []).extend(f"seed {seed}: {b}" for b in bad)
    return [Check("domain", name, not bad, "; ".join(bad[:5])) for name, bad in found.items()]


LAYER_FUNCS = {"static": static, "smoke": smoke, "reachability": reachability, "domain": domain}


def check_family(family: str, seeds: int = 3, variants: list[str] | None = None) -> list[Check]:
    fam = get_family(family)
    ref = REFERENCES[family]()
    chosen = list(range(seeds))
    out: list[Check] = []
    for layer in LAYERS:
        out += LAYER_FUNCS[layer](fam, ref, chosen, list(variants or []))
    return out


def render(family: str, checks: list[Check]) -> str:
    lines = [f"check-env {family}", "", "| layer | check | result | detail |", "| --- | --- | --- | --- |"]
    for c in checks:
        lines.append(f"| {c.layer} | {c.name} | {'pass' if c.ok else 'FAIL'} | {c.detail} |")
    failed = sum(not c.ok for c in checks)
    lines += ["", f"{len(checks) - failed}/{len(checks)} checks pass" + (f", {failed} FAIL" if failed else "")]
    return "\n".join(lines)
