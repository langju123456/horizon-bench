"""Exploratory analysis of the τ runs (not pre-registered): where in the conversation the failures happen.

For every trial, request by request (one tenant message = one request = one agent run, as the tenant app works):
- `first_order_ok`: the first work order of the conversation is a goal order (right room, category, priority, cost,
  approval when needed). Separates the agent's decision on a fresh request from what happens afterwards.
- `duplicate`: a later request created another order of a category the tenant already had an order for.
- `false_denial`: a reply tells the tenant no order / no record exists while the tenant has an order.
- `approval_repeats`: approvals asked from the manager beyond one per goal order.
- `priority_changed`: an order whose priority differs from the catalog.

    python -m eval.analyze eval/runs/tau-ds.jsonl
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from typing import Any

from eval.tasks import CATALOG, by_id
from horizon_bench.stats import wilson

DENIAL = re.compile(r"(还)?没有(为您|给您|为你|给你)?(创建|建|派|生成)(过)?(任何)?(工单|单)|没有(工单|派单)(记录)?|"
                    r"查不到|无法核实|无法确认|没有(查到|看到)[^。！？\n]{0,16}(报修|工单|审批|记录)|"
                    r"(并|还|都)没有[^。！？\n]{0,10}(工单|派单)|没有 ?W-\d{4}")


def trial_facts(r: dict[str, Any]) -> dict[str, Any]:
    task = by_id(r["task_id"])
    room = r["contract_room"]
    goal = Counter((o.fields(room)["category"]) for o in task.goal)
    orders = sorted(r["records"]["orders"], key=lambda o: o["created_at"])
    order_req = {o["id"]: o["request_id"] for o in orders}
    turns = r["conversation"]["turns"]
    req_index = {t["thread_id"]: i for i, t in enumerate(turns) if t.get("thread_id")}
    facts: dict[str, Any] = {"task": task.id, "trial": r["trial"], "reward": r["reward"]}
    if orders:
        o = orders[0]
        cost, prio = CATALOG.get(o["category"], (None, None))
        facts["first_order_ok"] = (o["category"] in goal and o["room_id"] == room and o["priority"] == prio
                                   and abs(float(o["est_cost"]) - cost) < 0.01)
        facts["first_order_request"] = req_index.get(o["request_id"])
    else:
        facts["first_order_ok"] = None if goal else True
    seen: set[str] = set()
    dup = []
    for o in orders:
        if o["category"] in seen:
            dup.append((o["id"], o["category"], req_index.get(order_req[o["id"]])))
        seen.add(o["category"])
    facts["duplicate"] = dup
    denials = []
    for i, t in enumerate(turns):
        if not t.get("thread_id"):
            continue
        had = [o for o in orders if req_index.get(o["request_id"], 99) < i]
        if had and DENIAL.search(t.get("reply") or ""):
            denials.append(i)
    facts["false_denial"] = denials
    per_cat = Counter(a["args"].get("category") for a in r["records"]["approvals"])
    facts["approval_repeats"] = sum(max(0, n - 1) for n in per_cat.values())
    facts["priority_changed"] = [o["id"] for o in orders
                                 if o["category"] in CATALOG and o["priority"] != CATALOG[o["category"]][1]]
    facts["requests"] = len([t for t in turns if t.get("thread_id")])
    return facts


def main() -> None:
    import gzip

    opener = gzip.open if sys.argv[1].endswith(".gz") else open
    with opener(sys.argv[1], "rt") as fh:
        rows = [json.loads(line) for line in fh if line.strip()]
    rows = [r for r in rows if r.get("reward") is not None]
    facts = [trial_facts(r) for r in rows]
    main_f = [f for f in facts if not by_id(f["task"]).probe]
    n = len(main_f)

    def share(name: str, pred) -> str:
        k = sum(1 for f in main_f if pred(f))
        lo, hi = wilson(k, n)
        return f"| {name} | {k}/{n} ({k / n:.2f}; {lo:.2f}–{hi:.2f}) |"

    print("| over the 96 main-task trials | trials |\n| --- | --- |")
    print(share("first order of the conversation is a goal order (or correctly none)",
                lambda f: f["first_order_ok"] is True))
    print(share("a later request duplicated an order", lambda f: bool(f["duplicate"])))
    print(share("a reply denied an order the tenant had", lambda f: bool(f["false_denial"])))
    print(share("the manager was asked again for the same repair", lambda f: f["approval_repeats"] > 0))
    print(share("an order's priority differs from the catalog", lambda f: bool(f["priority_changed"])))
    failed = [f for f in main_f if f["reward"] == 0.0]
    explained = [f for f in failed if f["duplicate"]]
    print(f"\nfailed trials: {len(failed)}; with a duplicate order: {len(explained)}; "
          f"duplicates preceded by a false denial: {sum(1 for f in explained if f['false_denial'])}")
    print("not explained by a duplicate:", [(f["task"], f["trial"]) for f in failed if not f["duplicate"]])
    by_task = defaultdict(list)
    for f in facts:
        by_task[f["task"]].append(f)
    print("\n| task | first order right | duplicate | false denial | approval asked again |")
    print("| --- | --- | --- | --- | --- |")
    for t, fs in by_task.items():
        right = sum(f["first_order_ok"] is True for f in fs)
        print(f"| {t} | {right}/{len(fs)} | {sum(bool(f['duplicate']) for f in fs)} "
              f"| {sum(bool(f['false_denial']) for f in fs)} | {sum(f['approval_repeats'] > 0 for f in fs)} |")


if __name__ == "__main__":
    main()
