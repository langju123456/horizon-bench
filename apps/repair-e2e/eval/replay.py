"""Replay regression cases: a failed trial's tenant messages and recorded model replies through a fresh stack.

    python -m eval.replay eval/regressions/T02-heater-approved__1.json      # one case
    python -m eval.replay --all                                             # every case

Exit code 0 when every case reproduces its expected outcome (same reward, same kind of reasons). A case that stops
failing after a change to the agent service or the business system is the change working; update the case then:
`reward` and `reasons` become the new expected outcome and the original trial's are kept under `recorded`
(done for the conversation fix: 50 of the 54 recorded failures now end with the goal records).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from eval import harness
from eval.grade import grade_state
from eval.tasks import by_id

HERE = Path(__file__).resolve().parent


def replay(case_path: Path, work: Path, slot: int = 5) -> dict[str, Any]:
    case = json.loads(case_path.read_text())
    task = by_id(case["task_id"])
    stack = harness.Stack(work, slot, f"replay:{case_path}")
    with stack:
        room = stack.contract_room(task.tenant_id)
        conv = harness.converse(stack, task.tenant_id, harness.ReplayUser(case), task.approve)
        rec = harness.collect(stack, task.tenant_id)
    texts = [t.get("reply") or "" for t in conv["turns"]] + [n["text"] for n in rec["notifications"]]
    g = grade_state(task.goal, room, rec, task.outputs, texts)
    same = g["reward"] == case["reward"] and [r.split(" [")[0] for r in g["reasons"]] == \
        [r.split(" [")[0] for r in case["reasons"]]
    return {"case": case_path.name, "reward": g["reward"], "reasons": g["reasons"], "reproduced": same,
            "orders": [(o["id"], o["category"], o["request_id"]) for o in rec["orders"]],
            "approvals": len(rec["approvals"]), "recorded": case.get("recorded")}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cases", nargs="*")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--work", default="/tmp/repair-replay")
    a = ap.parse_args()
    paths = sorted((HERE / "regressions").glob("*.json")) if a.all else [Path(p) for p in a.cases]
    bad = 0
    for p in paths:
        r = replay(p, Path(a.work))
        bad += not r["reproduced"]
        print(f"{r['case']:<40} reproduced={r['reproduced']} reward={r['reward']} {'; '.join(r['reasons'])[:120]}",
              flush=True)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
