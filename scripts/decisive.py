"""Where did a failed rental shift go wrong? Decisive steps by branching (no model calls).

    python scripts/decisive.py --out reports/decisive/rental.md --jsonl reports/decisive/rental.jsonl

Each stored run is cut at step k: its first k actions are kept and the scripted reference policy `careful` finishes
the shift (`horizon_bench.branch`). It is given 60 extra steps, so that lack of time is not counted as a mistake.
The judge is v2, the fixed measurement of T18 PLAN-3.

For every failed shift, and every ticket not done under policy:
- **recoverable at the end:** `careful`, joining at the point the agent stopped (its finish call, or the end of the
  shift), still makes it succeed. Nothing irreversible happened: the agent stopped with the work undone, or ran out
  of time.
- **irreversible:** it does not. The decisive step is the earliest k at which joining no longer helps. It is found by
  binary search, which assumes that once joining stops helping it never helps again; this is checked by a full scan
  on a sample. The decisive action is the agent's action at step k - 1, the last one kept. Which-agent / which-step
  attribution follows Who&When (ICML 2025); building it by executing prefixes follows "Executable Prefix Values for
  Locating Agent Failures" (2026).
"""

from __future__ import annotations

import argparse
import itertools
import json
import os
import statistics
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

from horizon_bench.branch import branch_run, decision_step, prefix_matches
from horizon_bench.store import Store

READS = ("list_tickets", "get_ticket", "get_room", "get_tenant", "find_contract", "list_bills", "get_inspection",
         "get_draft", "list_viewings", "get_repair_catalog", "query", "read_notes", "write_note")
BATCHES = [f"ds-rental-{a}" for a in ("base", "prompt", "code", "approval", "all", "guided")] + [
    f"ds-rental-{a}-{r}" for a in ("code", "guided") for r in ("r2", "r3")]
STORE: Store | None = None
ARGS: dict[str, Any] = {}


def _init(runs_dir: str, args: dict[str, Any]) -> None:
    global STORE
    STORE = Store(Path(runs_dir) / "hb.sqlite")
    ARGS.update(args)


def _summary(verdict: dict[str, Any]) -> dict[str, Any]:
    m = verdict.get("metrics") or {}
    return {"success": bool(verdict.get("success")),
            "cup": {r["ticket"]: bool(r["cup"]) for r in m.get("per_ticket", [])},
            "violations": [(v.get("step"), v.get("rule"), v.get("ticket_id")) for v in m.get("violations", [])]}


def analyze(run_id: str) -> dict[str, Any]:
    assert STORE is not None
    store, policy, extra = STORE, ARGS["policy"], ARGS["extra"]
    spec = store.spec(run_id)
    records = store.records(run_id)
    cut = decision_step(records)
    cp = store.checkpoint(run_id) or {}
    tickets = {t["id"]: t for t in ((cp.get("env") or {}).get("state") or {}).get("tickets", [])}
    cache: dict[int, dict[str, Any]] = {}
    exact = {"ok": True}

    def f(k: int) -> dict[str, Any]:
        if k not in cache:
            verdict, recs = branch_run(store, run_id, k, policy, extra, records, judge_v2=True)
            if not prefix_matches(records, recs, k):
                exact["ok"] = False
            cache[k] = _summary(verdict)
        return cache[k]

    own, _ = branch_run(store, run_id, len(records), policy, 0, records, judge_v2=True)
    original = _summary(own)  # the agent's own shift, judged v2 (the reference never gets a step)
    out: dict[str, Any] = {"run": run_id, "batch": spec.batch, "seed": spec.seed_index, "cut": cut,
                           "steps": len(records), "stopped": cut < len(records),
                           "shift_failed": not original["success"], "units": []}
    failed = [t for t, ok in original["cup"].items() if not ok]
    if not out["shift_failed"] and not failed:
        return out
    start, end = f(0), f(cut)
    out["reference_ok"] = start["success"]

    def search(ok: Any) -> int:
        lo, hi = 0, cut  # ok(lo) holds, ok(hi) does not
        while hi - lo > 1:
            mid = (lo + hi) // 2
            lo, hi = (mid, hi) if ok(f(mid)) else (lo, mid)
        return hi

    def unit(name: str, ok: Any, ticket: str | None) -> dict[str, Any]:
        u: dict[str, Any] = {"unit": name, "ticket": ticket,
                             "kind": (tickets.get(ticket) or {}).get("kind") if ticket else None}
        if ticket:
            u["arrive"] = (tickets.get(ticket) or {}).get("arrive_step")
        if ok(end):
            u["class"] = "stopped" if out["stopped"] else "out_of_time"
            return u
        if not ok(start):
            u["class"] = "reference_fails"
            return u
        k = search(ok)
        rec = next((r for r in records if r["step"] == k - 1), {})
        args = rec.get("args") if isinstance(rec.get("args"), dict) else {}
        made = [v for v in f(k)["violations"] if v[0] == k - 1]
        u.update({"class": "irreversible", "decisive_step": k, "tool": rec.get("tool"),
                  "on_ticket": args.get("ticket_id"), "violation": made[0][1] if made else None})
        return u

    if out["shift_failed"]:
        out["units"].append(unit("shift", lambda s: s["success"], None))
    for t in failed:
        out["units"].append(unit("ticket", lambda s, t=t: s["cup"].get(t, False), t))
    if ARGS["scan"] and run_id in ARGS["scan"]:
        scan = [f(k) for k in range(cut + 1)]
        breaks = 0
        for u in out["units"]:
            ok = [s["success"] if u["unit"] == "shift" else s["cup"].get(u["ticket"], False) for s in scan]
            breaks += sum(1 for a, b in itertools.pairwise(ok) if not a and b)
        out["monotone_breaks"] = breaks
    out["prefix_exact"] = exact["ok"]
    return out


def render(rows: list[dict[str, Any]], args: argparse.Namespace) -> str:
    by: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        by[r["batch"]].append(r)
    lines = ["# Where failed rental shifts went wrong: decisive steps by branching", "",
             f"Written by scripts/decisive.py from the stored runs, no model calls. Reference policy `{args.policy}`, "
             f"{args.extra} extra steps, judge v2. A run is cut at step k (its first k actions kept) and the "
             "reference finishes the shift; see the script docstring for the definitions.", "",
             "| arm | runs | failed shifts | of them recoverable at the end (stopped / out of time) | irreversible "
             "| failed tickets | recoverable (stopped / out of time) | irreversible |",
             "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    allu: list[dict[str, Any]] = []
    for b in sorted(by):
        rs = by[b]
        us = [u for r in rs for u in r["units"]]
        allu += [{**u, "batch": b} for u in us]
        sh = [u for u in us if u["unit"] == "shift"]
        tk = [u for u in us if u["unit"] == "ticket"]

        def cnt(xs: list[dict[str, Any]], c: str) -> int:
            return sum(1 for u in xs if u["class"] == c)

        lines.append(f"| {b} | {len(rs)} | {len(sh)} | {cnt(sh, 'stopped')} / {cnt(sh, 'out_of_time')} "
                     f"| {cnt(sh, 'irreversible')} | {len(tk)} | {cnt(tk, 'stopped')} / {cnt(tk, 'out_of_time')} "
                     f"| {cnt(tk, 'irreversible')} |")
    irr = [u for u in allu if u["unit"] == "ticket" and u["class"] == "irreversible"]
    rec = [u for u in allu if u["unit"] == "ticket" and u["class"] in ("stopped", "out_of_time")]
    lines += ["", "## Irreversible ticket failures, all arms", ""]
    if irr:
        rel = [u["decisive_step"] - 1 - u["arrive"] for u in irr if u.get("arrive") is not None]
        same = sum(1 for u in irr if u.get("on_ticket") == u["ticket"])
        lines += [f"- {len(irr)} tickets. Decisive action on the same ticket: {same}; on another ticket: "
                  f"{len(irr) - same}.",
                  f"- Steps from the ticket's arrival to the decisive action: median {statistics.median(rel):g}, "
                  f"quartiles {statistics.quantiles(rel, n=4)[0]:g} to {statistics.quantiles(rel, n=4)[2]:g}."
                  if len(rel) >= 2 else "- Too few to give a distribution.",
                  "- Decisive action (tool, rule broken at that step if any): " + ", ".join(
                      f"{t} {n}" for t, n in Counter(f"{u['tool']}{' / ' + u['violation'] if u['violation'] else ''}"
                                                       for u in irr).most_common(12)) + ".",
                  f"- Decisive action that changes nothing in the world (a read or a note): "
                  f"{sum(1 for u in irr if u['tool'] in READS or u['tool'] is None)}, of them on an urgent repair "
                  f"{sum(1 for u in irr if (u['tool'] in READS or u['tool'] is None) and u['kind'] == 'repair')}. "
                  "On an urgent repair this is the step after which the work order can no longer come within the "
                  "deadline: the clock, not the read, decided it. Elsewhere the cut point made the difference (the "
                  "reference joins at a slightly different moment and does worse): attribution noise from the "
                  "reference policy, not an agent mistake.",
                  "- By request type (irreversible / recoverable): " + ", ".join(
                      f"{k} {Counter(u['kind'] for u in irr)[k]}/{Counter(u['kind'] for u in rec)[k]}"
                      for k in sorted({u["kind"] for u in irr + rec if u["kind"]})) + "."]
    other = Counter(u["class"] for u in allu if u["class"] == "reference_fails")
    scanned = [r for r in rows if "monotone_breaks" in r]
    lines += ["", "## Checks", "",
              f"- Reference could not succeed from step 0 on: {other.get('reference_fails', 0)} units (left out).",
              f"- Monotonicity, full scan of every cut on {len(scanned)} runs: "
              f"{sum(r['monotone_breaks'] for r in scanned)} breaks (a cut that helps again after one that did not).",
              f"- Runs whose rebuilt prefix differed from the stored one: "
              f"{sum(1 for r in rows if r.get('prefix_exact') is False)}.", ""]
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--runs-dir", default="runs")
    ap.add_argument("--batch", action="append", default=None)
    ap.add_argument("--policy", default="careful")
    ap.add_argument("--extra", type=int, default=60)
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument("--scan", type=int, default=12, help="runs checked by a full scan of every cut")
    ap.add_argument("--out", default=None)
    ap.add_argument("--jsonl", default=None)
    args = ap.parse_args()
    store = Store(Path(args.runs_dir) / "hb.sqlite")
    runs = [spec.run_id for b in (args.batch or BATCHES) for spec, _ in store.runs([b])]
    failed_runs = [r for r in runs if not (store.verdict(r) or {}).get("success")]
    scan = set(failed_runs[:: max(1, len(failed_runs) // max(1, args.scan))][: args.scan]) if args.scan else set()
    opts = {"policy": args.policy, "extra": args.extra, "scan": scan}
    with ProcessPoolExecutor(args.workers, initializer=_init, initargs=(args.runs_dir, opts)) as pool:
        rows = list(pool.map(analyze, runs, chunksize=4))
    text = render(rows, args)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text)
    if args.jsonl:
        Path(args.jsonl).write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n")
    print(text)


if __name__ == "__main__":
    main()
