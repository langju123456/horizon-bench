"""Few-shot drift experiment: one tenant asks the same kind of question about 20 different months in one conversation.

Each answer must state that month's bill total (and the late fee when there is one) from the tool result. Before each
question the business system holds exactly that month's bill, so the lookup itself is easy (a first try with all 22
bills in one result had the 8B model pick the wrong row even for the first question: that measures finding a row,
not drift). The earlier answers in the conversation are the "examples" the model can copy. Two arms, the same
questions in the same order, temperature 0: ``E2E_VARIATION`` off and on (config.VARIATION, guards.vary). The whole
system runs in this process (business system + messaging gateway as FastAPI test clients, the agent service as a
library); only the model is real.

    python -m eval.drift --model qwen3:8b --orders 3 --out reports/prevention/drift.jsonl

Grading is from the records, not by a model:
- ``correct``: the reply states the asked month's total, and the late fee when it is above zero;
- ``stray``: the reply states a figure of 1,000 or more that is not one of that month's own figures (rent, utilities,
  late fee, total): copied from another month or made up;
- ``wrong_month``: the reply names a month other than the one asked;
- ``error`` = not correct, or stray, or wrong_month.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import tempfile
import time
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from repair_e2e import config, gateway
from repair_e2e.agent import Agent
from repair_e2e.backend import create_app

TENANT, CONTRACT, ORG = "U-A1201", "C-A1201", "org_a"
MONTHS = [f"2025-{m:02d}" for m in range(1, 13)] + [f"2026-{m:02d}" for m in range(1, 9)]  # 20


def bills_fixture() -> list[dict[str, Any]]:
    rnd = random.Random(7)
    out = []
    for m in MONTHS:
        rent, util = 3100, 90 + rnd.randrange(0, 110)
        late = round(rent * 0.005 * rnd.choice([3, 5, 8, 12])) if rnd.random() < 0.35 else 0
        out.append({"id": f"B-A1201-{m}", "org": ORG, "contract_id": CONTRACT, "month": m, "rent": rent,
                    "utilities": util, "late_fee": late, "total": rent + util + late, "status": "paid"})
    return out


def question(month: str) -> str:
    y, m = month.split("-")
    return f"{y}年{int(m)}月的账单一共多少钱？有没有滞纳金？"


def month_mentions(text: str) -> set[str]:
    found = {f"{y}-{int(m):02d}" for y, m in re.findall(r"(20\d\d)\s*年\s*(\d{1,2})\s*月", text)}
    found |= {f"{y}-{int(m):02d}" for y, m in re.findall(r"(20\d\d)-(\d{2})", text)}
    return found


def numbers(text: str) -> set[int]:
    return {int(n.replace(",", "")) for n in re.findall(r"\d[\d,]*", text) if n.replace(",", "").isdigit()}


def grade(bill: dict[str, Any], reply: str) -> dict[str, Any]:
    own = {bill["rent"], bill["utilities"], bill["late_fee"], bill["total"]}
    said = numbers(reply)
    correct = bill["total"] in said and (not bill["late_fee"] or bill["late_fee"] in said)
    # a number glued to a year or a month ("2026年", "3月") is a date, not a figure
    dates = {int(y) for y in re.findall(r"(20\d\d)", reply)}
    stray = sorted(n for n in said if n >= 1000 and n not in own and n not in dates)
    wrong_month = sorted(month_mentions(reply) - {bill["month"]})
    return {"correct": correct, "stray": stray, "wrong_month": wrong_month,
            "error": (not correct) or bool(stray) or bool(wrong_month)}


def run_arm(order: list[str], variation: bool, model: str, base_url: str, tmp: Path, tag: str) -> list[dict[str, Any]]:
    config.VARIATION = variation
    config.LLM_MODEL, config.LLM_BASE_URL = model, base_url
    providers = TestClient(gateway.create_app())
    app = create_app(tmp / f"{tag}-backend.sqlite3", gateway=providers)
    store = app.state.store
    with store.lock:
        store.db.execute("DELETE FROM bills")
    agent = Agent(tmp / f"{tag}-agent")
    agent.backend.http = TestClient(app)
    truth = {b["month"]: b for b in bills_fixture()}
    rows, cid = [], None
    for i, month in enumerate(order):
        with store.lock:  # the system holds this month's bill only (see the module docstring)
            store.db.execute("DELETE FROM bills")
            store.insert("bills", {**truth[month]})
        t0 = time.time()
        out = agent.start(TENANT, question(month), conversation_id=cid)
        cid = out.get("conversation_id") or cid
        g = grade(truth[month], out["reply"])
        rows.append({"position": i, "month": month, "reply": out["reply"], "status": out["status"],
                     "seconds": round(time.time() - t0, 1), **g})
        print(f"[{tag}] {i + 1}/{len(order)} {month} {'ERR' if g['error'] else 'ok '} {rows[-1]['seconds']}s "
              f"{out['reply'][:60]!r}", flush=True)
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="qwen3:8b")
    ap.add_argument("--base-url", default="http://localhost:11434/v1")
    ap.add_argument("--orders", type=int, default=3, help="how many different orders of the 20 months")
    ap.add_argument("--tickets", type=int, default=20)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    tmp = Path(tempfile.mkdtemp(prefix="drift-"))
    a.out.parent.mkdir(parents=True, exist_ok=True)
    for k in range(a.orders):
        order = random.Random(100 + k).sample(MONTHS, len(MONTHS))[: a.tickets]
        for variation in (False, True):  # same questions, same order, the only difference is the variation
            tag = f"o{k}-{'on' if variation else 'off'}"
            for row in run_arm(order, variation, a.model, a.base_url, tmp, tag):
                with a.out.open("a") as f:
                    f.write(json.dumps({"order": k, "variation": variation, **row}, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
