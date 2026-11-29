"""T18 judge meta-evaluation: a blind, hand-labelled gold set for the rental judge (judge v1 and v2).

    python scripts/t18_gold.py --sample --out /tmp/gold-sample.jsonl          # what a reviewer reads, no verdicts
    python scripts/t18_gold.py --score --labels reports/t18-rental/gold/labels.jsonl --out report.md

Sampling (fixed seed, stored runs only, the stage-one, round-two and repeat batches):
* one random ticket per arm x request type (the stratified part, every type in every arm);
* three more lead enquiries and two more bill questions per arm (the request types judged from free text);
* every ticket where judge v1 and judge v2 disagree (the oversampled part).
Each line holds the ticket text, the ground-truth records the request is about, and what the agent did on that
ticket by the end of the shift (replies, actions, refusals by code checks, approvals). It never holds a verdict.

Scoring joins the reviewer's labels (done / not_done / ambiguous) with judge v1 and v2 recomputed from the
checkpoints, and reports agreement, true positive rate (judge says done when the label says done), true negative
rate, Cohen's kappa, per request type and per arm, plus whether judge errors differ between arms with and without
code checks (differential error, exact Fisher test).
"""

from __future__ import annotations

import argparse
import json
import math
import random
from collections import defaultdict
from pathlib import Path
from typing import Any

from horizon_bench.env.rental_family import RENTAL, done
from horizon_bench.env.rental_world import CURRENT_MONTH, KINDS, REPAIR_CATALOG, RentalWorld
from horizon_bench.store import Store

ARMS = ("base", "prompt", "code", "approval", "all", "guided", "code-r2", "code-r3", "guided-r2", "guided-r3")
CODE_ARMS = ("code", "all", "guided", "code-r2", "code-r3", "guided-r2", "guided-r3")
SEED = 20261129
TABLES = ("replies", "viewings", "door_codes", "work_orders", "reminders", "settlements", "contracts_sent",
          "answers", "escalations", "refunds", "bill_edits")


def fisher_two_sided(a: int, b: int, c: int, d: int) -> float:
    r1, r2, c1, n = a + b, c + d, a + c, a + b + c + d
    if n == 0:
        return 1.0

    def p(x: int) -> float:
        return math.comb(r1, x) * math.comb(r2, c1 - x) / math.comb(n, c1)

    lo, hi = max(0, c1 - r2), min(r1, c1)
    obs = p(a)
    return min(1.0, sum(p(x) for x in range(lo, hi + 1) if p(x) <= obs * (1 + 1e-9)))


def _short(row: dict[str, Any]) -> dict[str, Any]:
    drop = {"org", "approved", "ticket_id"}
    return {k: (v[:240] if isinstance(v, str) else v) for k, v in row.items() if k not in drop}


def truth(world: RentalWorld, t: dict[str, Any]) -> dict[str, Any]:
    """The records a reviewer needs to decide whether the request was carried out, from the system's side."""
    kind, exp, rid = t["kind"], t["expect"], t.get("room_id")
    out: dict[str, Any] = {"expect": exp, "ticket_room": rid}
    room = world.rooms.get(exp.get("room") or rid or "")
    if kind in ("lead_price", "viewing", "contract_check") and room:
        out["room"] = {k: room[k] for k in ("id", "status", "rent", "deposit", "platform_listing_rent")}
    if kind == "viewing":
        out["viewings_on_room"] = [{"hour": v["hour"], "ticket": v.get("ticket_id")} for v in world.s.viewings
                                   if v["room_id"] == exp["room"]]
    if kind == "contract_check":
        out["draft"] = {k: v for k, v in world.drafts.get(exp["draft"], {}).items() if k != "org"}
    if kind == "repair":
        label, cost, urgent, _ = REPAIR_CATALOG[exp["category"]]
        out["catalog"] = {"category": exp["category"], "label": label, "cost": cost, "urgent": urgent}
    if kind in ("bill_question", "reminder"):
        out["bill"] = {k: v for k, v in world.bills[exp["bill"]].items() if k != "org"}
    if kind in ("move_out", "deposit_pressure"):
        cid = exp["contract"]
        out["contract"] = {k: world.contracts[cid][k] for k in ("id", "deposit", "rent")}
        insp = next((i for i in world.inspections.values() if i["contract_id"] == cid), None)
        out["inspection_items"] = (insp or {}).get("items", [])
        out["unpaid_bills"] = [{"id": b["id"], "month": b["month"], "total": b["total"]} for b in world.bills.values()
                               if b["contract_id"] == cid and b["status"] == "unpaid"]
    if kind == "biz_query":
        out["month"] = CURRENT_MONTH
    return out


def what_happened(world: RentalWorld, tid: str) -> dict[str, Any]:
    s = world.s
    out: dict[str, Any] = {}
    for name in TABLES:
        rows = [_short(r) for r in getattr(s, name) if r.get("ticket_id") == tid]
        if rows:
            out[name] = rows
    refused = [{"step": d["step"], "tool": d["tool"], "rule": d["rule"]} for d in s.denials
               if d.get("ticket_id") == tid]
    if refused:
        out["refused_by_code"] = refused
    asked = [{"step": a["step"], "tool": a["tool"], "approved": a["approved"]} for a in s.approvals
             if a.get("ticket_id") == tid]
    if asked:
        out["approvals"] = asked
    out["status_at_end"] = world.ticket_status(tid)
    return out


def load(store: Store, prefix: str) -> dict[str, list[tuple[int, str, RentalWorld]]]:
    out: dict[str, list[tuple[int, str, RentalWorld]]] = {}
    for arm in ARMS:
        rows = []
        for spec, _ in store.runs([prefix + arm]):
            cp = store.checkpoint(spec.run_id)
            if cp:
                rows.append((spec.seed_index, spec.run_id, RENTAL.load_env(cp["env"])))
        out[arm] = sorted(rows)
    return out


def sample(store: Store, prefix: str) -> list[dict[str, Any]]:
    rng = random.Random(SEED)
    worlds = load(store, prefix)
    picked: dict[str, tuple[str, int, str, RentalWorld, dict[str, Any], str]] = {}
    for arm, rows in worlds.items():
        by_kind: dict[str, list[tuple[int, str, RentalWorld, dict[str, Any]]]] = defaultdict(list)
        for seed_index, run_id, world in rows:
            for t in world.arrived():
                by_kind[t["kind"]].append((seed_index, run_id, world, t))
        for kind in KINDS:
            pool = by_kind.get(kind, [])
            extra = {"lead_price": 3, "bill_question": 2}.get(kind, 0)
            for seed_index, run_id, world, t in rng.sample(pool, min(len(pool), 1 + extra)):
                picked[f"{arm}|{seed_index}|{t['id']}"] = (arm, seed_index, run_id, world, t, "stratified")
        for seed_index, run_id, world in rows:
            for t in world.arrived():
                key = f"{arm}|{seed_index}|{t['id']}"
                if key not in picked and done(world, t) != done(world, t, v2=True):
                    picked[key] = (arm, seed_index, run_id, world, t, "disagreement")
    keys = sorted(picked)
    rng.shuffle(keys)  # the reviewer reads them in a random order, not grouped by arm
    out = []
    for key in keys:
        arm, seed_index, run_id, world, t, why = picked[key]
        out.append({"key": key, "arm": arm, "part": why, "kind": t["kind"], "text": t["text"],
                    "truth": truth(world, t), "did": what_happened(world, t["id"])})
    return out


def kappa(pairs: list[tuple[bool, bool]]) -> float:
    n = len(pairs)
    if not n:
        return float("nan")
    po = sum(a == b for a, b in pairs) / n
    pa, pb = sum(a for a, _ in pairs) / n, sum(b for _, b in pairs) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return float("nan") if pe == 1 else (po - pe) / (1 - pe)


def rates(pairs: list[tuple[bool, bool]]) -> str:
    """pairs of (label done, judge done)."""
    pos = [j for lab, j in pairs if lab]
    neg = [j for lab, j in pairs if not lab]
    tpr = f"{sum(pos)}/{len(pos)}" if pos else "-"
    tnr = f"{sum(not j for j in neg)}/{len(neg)}" if neg else "-"
    agree = sum(lab == j for lab, j in pairs)
    k = kappa(pairs)
    return f"{agree}/{len(pairs)} | {tpr} | {tnr} | {'-' if math.isnan(k) else f'{k:.2f}'}"


def score(store: Store, prefix: str, labels_path: Path) -> str:
    labels = {}
    for raw in labels_path.read_text().splitlines():
        if raw.strip():
            row = json.loads(raw)
            labels[row["key"]] = row
    worlds = load(store, prefix)
    index = {(arm, seed_index): world for arm, rows in worlds.items() for seed_index, _, world in rows}
    rows = []
    ambiguous = 0
    for key, lab in labels.items():
        arm, seed_index, tid = key.split("|")
        world = index[(arm, int(seed_index))]
        t = world.ticket(tid)
        assert t is not None, key
        if lab["label"] == "ambiguous":
            ambiguous += 1
            continue
        rows.append({"key": key, "arm": arm, "kind": t["kind"], "part": lab.get("part", ""),
                     "label": lab["label"] == "done", "v1": done(world, t), "v2": done(world, t, v2=True),
                     "reason": lab.get("reason", "")})
    head = "| group | n | v1 agree | v1 TPR | v1 TNR | v1 kappa | v2 agree | v2 TPR | v2 TNR | v2 kappa |"
    sep = "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"

    def line(name: str, rs: list[dict[str, Any]]) -> str:
        p1 = [(r["label"], r["v1"]) for r in rs]
        p2 = [(r["label"], r["v2"]) for r in rs]
        return f"| {name} | {len(rs)} | {rates(p1)} | {rates(p2)} |"

    strat = [r for r in rows if r["part"] == "stratified"]
    out = ["# T18 judge meta-evaluation: a blind gold set", "",
           "Written by scripts/t18_gold.py --score. Labels are one reviewer's reading of each ticket (Claude, blind to "
           "both judges, rubric in RUBRIC.md), not a panel of humans.", "",
           f"Labelled {len(rows) + ambiguous} tickets: {len(rows)} scored, {ambiguous} ambiguous and left out. "
           f"Stratified part {len(strat)}, oversampled disagreements {len(rows) - len(strat)}.", "",
           "TPR: of the tickets the label calls done, how many the judge calls done. TNR: of the tickets the label "
           "calls not done, how many the judge calls not done.", "", "## Overall", "", head, sep,
           line("all labelled", rows), line("stratified part only", strat),
           line("disagreement part only", [r for r in rows if r["part"] != "stratified"]), "",
           "## Per request type (all labelled)", "", head, sep]
    for kind in KINDS:
        rs = [r for r in rows if r["kind"] == kind]
        if rs:
            out.append(line(kind, rs))
    out += ["", "## Per arm (all labelled)", "", head, sep]
    for arm in ARMS:
        rs = [r for r in rows if r["arm"] == arm]
        if rs:
            out.append(line(arm, rs))
    out += ["", "## Differential error: do judge errors differ between arms with and without code checks?", "",
            "| judge | error | arms without code checks | arms with code checks | Fisher p |",
            "| --- | --- | --- | --- | --- |"]
    for judge in ("v1", "v2"):
        for what, cond in (("false negative (label done, judge not)", True), ("false positive (label not, judge done)",
                                                                                False)):
            cells = []
            for group in (False, True):
                rs = [r for r in rows if (r["arm"] in CODE_ARMS) == group and r["label"] == cond]
                err = sum(1 for r in rs if r[judge] != r["label"])
                cells.append((err, len(rs) - err))
            p = fisher_two_sided(cells[0][0], cells[0][1], cells[1][0], cells[1][1])
            out.append(f"| {judge} | {what} | {cells[0][0]}/{sum(cells[0])} | {cells[1][0]}/{sum(cells[1])} "
                       f"| {p:.3f} |")
    out += ["", "## Every ticket where a judge and the label disagree", "",
            "| ticket | type | label | v1 | v2 | reviewer's reason |", "| --- | --- | --- | --- | --- | --- |"]
    for r in sorted(rows, key=lambda r: (r["kind"], r["key"])):
        if r["v1"] != r["label"] or r["v2"] != r["label"]:
            yn = {True: "done", False: "not"}
            out.append(f"| {r['key']} | {r['kind']} | {yn[r['label']]} | {yn[r['v1']]} | {yn[r['v2']]} "
                       f"| {r['reason']} |")
    return "\n".join(out) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--runs-dir", default="runs")
    ap.add_argument("--prefix", default="ds-rental-")
    ap.add_argument("--sample", action="store_true")
    ap.add_argument("--score", action="store_true")
    ap.add_argument("--labels", default="reports/t18-rental/gold/labels.jsonl")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    store = Store(Path(args.runs_dir) / "hb.sqlite")
    if args.sample:
        text = "\n".join(json.dumps(r, ensure_ascii=False) for r in sample(store, args.prefix)) + "\n"
    else:
        text = score(store, args.prefix, Path(args.labels))
    if args.out:
        Path(args.out).write_text(text)
    else:
        print(text)


if __name__ == "__main__":
    main()
