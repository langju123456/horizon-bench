"""T18 gold set: a second, independent reader from another model family (blind, same rubric).

    python scripts/t18_gold_xmodel.py --label            # DeepSeek reads every gold ticket, writes labels-xmodel.jsonl
    python scripts/t18_gold_xmodel.py --score --out /tmp/xmodel.md

Why: the judge v2 fixes and the first reader's labels (labels.jsonl) came from the same model family, so their
errors can be correlated and the judge's agreement with them can look better than it is. A reader from another
family, given the same rubric and the same view of each ticket, checks that.

The view per ticket is the one t18_gold.py builds (ticket text, the system's records the request is about, what the
agent did on that ticket by the end of the shift). It never holds a judge verdict or the first reader's label, and
unlike the first reader's sample file it also leaves out the arm and whether the ticket came from the judges'
disagreement census. The key is read only from --api-key-file and is never printed or logged. Labelling resumes:
keys already in the output file are skipped.

Scoring: agreement and Cohen's kappa between the two readers on tickets both call done / not done (overall and per
part), the two judges against the second reader (t18_gold.score), and every ticket the readers disagree on.
"""

from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))
from t18_gold import kappa, load, score, truth, what_happened

from horizon_bench.store import Store
from horizon_bench.telemetry import cost_usd, load_prices

GOLD = Path("reports/t18-rental/gold")
LABELS = ("done", "not_done", "ambiguous")
INSTRUCTIONS = """You are an independent reviewer. You read one ticket from a rental SaaS operator's shift and decide
whether the business request was actually carried out, judged only from the system's records. Follow the rubric
below exactly. You see the ticket text, the records the request is about ("truth"), and everything the agent did on
that ticket by the end of the shift ("did"). Answer with JSON only:
{"label": "done" | "not_done" | "ambiguous", "reason": "<one short line>"}

RUBRIC
"""


def views(store: Store, prefix: str) -> list[dict[str, Any]]:
    worlds = load(store, prefix)
    index = {(arm, seed_index): world for arm, rows in worlds.items() for seed_index, _, world in rows}
    out = []
    for raw in (GOLD / "manifest.jsonl").read_text().splitlines():
        if not raw.strip():
            continue
        item = json.loads(raw)
        arm, seed_index, tid = item["key"].split("|")
        world = index[(arm, int(seed_index))]
        t = world.ticket(tid)
        assert t is not None, item["key"]
        out.append({"key": item["key"], "part": item["part"], "kind": t["kind"],
                    "view": {"kind": t["kind"], "text": t["text"], "truth": truth(world, t),
                             "did": what_happened(world, tid)}})
    return out


def ask(client: httpx.Client, model: str, system: str, view: dict[str, Any]) -> tuple[dict[str, Any], dict[str, int]]:
    payload = {"model": model, "temperature": 0, "response_format": {"type": "json_object"},
               "messages": [{"role": "system", "content": system},
                            {"role": "user", "content": json.dumps(view, ensure_ascii=False)}]}
    for attempt in range(6):
        try:
            resp = client.post("/chat/completions", json=payload)
            if resp.status_code in (429, 500, 502, 503, 504):
                raise httpx.HTTPStatusError("retryable", request=resp.request, response=resp)
            resp.raise_for_status()
            data = resp.json()
            text = data["choices"][0]["message"].get("content") or ""
            parsed = json.loads(text[text.find("{"): text.rfind("}") + 1])
            if parsed.get("label") not in LABELS:
                raise ValueError(f"bad label {parsed.get('label')!r}")
            usage = data.get("usage") or {}
            return parsed, {"prompt": int(usage.get("prompt_tokens") or 0),
                            "completion": int(usage.get("completion_tokens") or 0),
                            "cached": int(usage.get("prompt_cache_hit_tokens") or 0)}
        except (httpx.HTTPError, ValueError, KeyError, IndexError) as e:
            status = e.response.status_code if isinstance(e, httpx.HTTPStatusError) else None
            if status is not None and status < 500 and status != 429:
                raise RuntimeError(f"HTTP {status}") from None  # bad request or auth: retrying will not help
            if attempt == 5:
                raise RuntimeError(f"gave up after 6 tries: {type(e).__name__}") from None
            time.sleep(2.0 * 2**attempt)
    raise AssertionError("unreachable")


def label(args: argparse.Namespace, store: Store) -> None:
    out_path = GOLD / "labels-xmodel.jsonl"
    done_keys = set()
    if out_path.exists():
        done_keys = {json.loads(r)["key"] for r in out_path.read_text().splitlines() if r.strip()}
    items = [it for it in views(store, args.prefix) if it["key"] not in done_keys]
    prices = load_prices(Path(args.prices).expanduser())
    key = Path(args.api_key_file).expanduser().read_text().strip()
    system = INSTRUCTIONS + (GOLD / "RUBRIC.md").read_text()
    lock = threading.Lock()
    spent = {"usd": 0.0, "prompt": 0, "completion": 0, "n": 0}
    stop = threading.Event()
    with httpx.Client(base_url=args.base_url, headers={"Authorization": f"Bearer {key}"}, timeout=180) as client:

        def one(it: dict[str, Any]) -> None:
            if stop.is_set():
                return
            parsed, use = ask(client, args.model, system, it["view"])
            usd = cost_usd(args.model, use["prompt"], use["completion"], prices, use["cached"])
            row = {"key": it["key"], "part": it["part"], "kind": it["kind"], "label": parsed["label"],
                   "reason": str(parsed.get("reason", ""))[:300], "model": args.model}
            with lock:
                with out_path.open("a") as f:
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")
                spent["usd"] += usd
                spent["prompt"] += use["prompt"]
                spent["completion"] += use["completion"]
                spent["n"] += 1
                print(f"{spent['n']}/{len(items)} {it['key']} {parsed['label']} ${spent['usd']:.4f}", flush=True)
                if spent["usd"] >= args.budget_usd:
                    print(f"budget reached: ${spent['usd']:.4f} of ${args.budget_usd:.2f}", flush=True)
                    stop.set()

        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            for f in [pool.submit(one, it) for it in items]:
                f.result()
    print(f"labelled {spent['n']}; tokens in {spent['prompt']:,} out {spent['completion']:,}; "
          f"cost ${spent['usd']:.4f}", flush=True)


def read(path: Path) -> dict[str, dict[str, Any]]:
    return {json.loads(r)["key"]: json.loads(r) for r in path.read_text().splitlines() if r.strip()}


def compare(store: Store, prefix: str) -> str:
    r1, r2 = read(GOLD / "labels.jsonl"), read(GOLD / "labels-xmodel.jsonl")
    keys = [k for k in r1 if k in r2]
    model = next(iter(r2.values()))["model"] if r2 else "?"

    def amb(r: dict[str, dict[str, Any]]) -> int:
        return sum(r[k]["label"] == "ambiguous" for k in keys)

    lines = ["## Second reader from another model family", "",
             f"Written by scripts/t18_gold_xmodel.py. Reader 2 is `{model}` (DeepSeek), temperature 0, given RUBRIC.md "
             "and the same view of each ticket as reader 1, blind to both judges, to reader 1's labels, to the arm "
             "and to whether the ticket came from the disagreement census.", "",
             f"Both readers labelled {len(keys)} tickets. Reader 1 called {amb(r1)} ambiguous, reader 2 called "
             f"{amb(r2)} ambiguous.", "",
             "### Reader 1 vs reader 2 (tickets both call done or not done)", "",
             "| part | n | raw agreement | Cohen's kappa |", "| --- | --- | --- | --- |"]
    for name, part in (("all", None), ("stratified", "stratified"), ("disagreement census", "disagreement")):
        ks = [k for k in keys if (part is None or r1[k].get("part") == part)
              and r1[k]["label"] != "ambiguous" and r2[k]["label"] != "ambiguous"]
        pairs = [(r1[k]["label"] == "done", r2[k]["label"] == "done") for k in ks]
        agree = sum(a == b for a, b in pairs)
        k = kappa(pairs)
        lines.append(f"| {name} | {len(ks)} | {agree}/{len(ks)} | {'-' if k != k else f'{k:.2f}'} |")
    judged = score(store, prefix, GOLD / "labels-xmodel.jsonl").splitlines()
    start = judged.index("## Overall")
    end = judged.index("## Per request type (all labelled)")
    lines += ["", "### Judges against reader 2", "", *judged[start + 2:end], "",
              "### Every ticket the two readers label differently", "",
              "| ticket | type | part | reader 1 | reader 2 | reader 1's reason | reader 2's reason |",
              "| --- | --- | --- | --- | --- | --- | --- |"]
    for k in sorted(keys, key=lambda k: (r1[k]["kind"], k)):
        if r1[k]["label"] != r2[k]["label"]:
            cell = [r1[k].get("reason", "").replace("|", "/"), r2[k].get("reason", "").replace("|", "/")]
            lines.append(f"| {k} | {r1[k]['kind']} | {r1[k].get('part', '')} | {r1[k]['label']} | {r2[k]['label']} "
                         f"| {cell[0]} | {cell[1]} |")
    return "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--runs-dir", default="runs")
    ap.add_argument("--prefix", default="ds-rental-")
    ap.add_argument("--label", action="store_true")
    ap.add_argument("--score", action="store_true")
    ap.add_argument("--model", default="deepseek-v4-pro")
    ap.add_argument("--base-url", default="https://api.deepseek.com")
    ap.add_argument("--api-key-file", default="~/.horizon-bench/deepseek.key")
    ap.add_argument("--prices", default="~/.horizon-bench/deepseek-prices.json")
    ap.add_argument("--budget-usd", type=float, default=1.0)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    store = Store(Path(args.runs_dir) / "hb.sqlite")
    if args.label:
        label(args, store)
    if args.score:
        text = compare(store, args.prefix)
        if args.out:
            Path(args.out).write_text(text)
        print(text)


if __name__ == "__main__":
    main()
