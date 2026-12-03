"""Run the LLM judges of reports/llm-judge/PLAN.md and cache every response (a rerun costs nothing).

    python scripts/llm_judge_run.py build            # items + per-ticket views, from the stored runs
    python scripts/llm_judge_run.py jury             # AgentRewardBench prompt, three judges, all items
    python scripts/llm_judge_run.py sa               # Simulated Annotators, calibration, cascade Flash > Pro
    python scripts/llm_judge_run.py retry            # re-ask unparsed jury answers with a longer limit
    python scripts/llm_judge_run.py jury2            # amendment 2: entity-sliced views, re-ask where they changed
    python scripts/llm_judge_run.py sa2              # round two: Flash SA on v2 views, calibration on test halves

Keys are read from ~/.horizon-bench/{deepseek,siliconflow}.key only. Each phase caps its own DeepSeek spend
(--budget-usd; the plan splits $3 as jury 1, sa 2) and the whole ds- spend must stay under the experiment cap
(--ds-cap, default 35). Each phase caches to its own file under runs/llm-judge/, so the two can run side by side.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
import threading
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from t18_gold import ARMS

from horizon_bench import llmjudge as lj
from horizon_bench.env.rental_family import RENTAL, done
from horizon_bench.env.rental_rules import rules_text
from horizon_bench.env.rental_world import IMPOSSIBLE, Ticket
from horizon_bench.store import Store

SEED = 20261129
HOME = Path.home() / ".horizon-bench"
OUT = Path("reports/llm-judge")
WORK = Path("runs/llm-judge")
TEST_BATCHES = ("ds-rental-v2-base", "ds-rental-v2-code", "ds-rental-v2-round3", "ds-rental-imp",
                "ds-rental-imp-redteam")
DEMO_BATCH = "ds-rental-v2-code"
N_ANNOT, K_DEMOS = 3, 3  # Trust or Escalate used K = N = 3 for Auto-J
ALPHA, DELTA = 0.1, 0.1
CASCADE = ("flash", "pro")  # PLAN amendment 1: Qwen left out of the cascade (SiliconFlow free-tier rate limit)
SPLITS = 50  # sa2 (PLAN-2): random halves of the test set as exchangeable calibration sets


def prices() -> dict[str, list[float]]:
    p = HOME / "deepseek-prices.json"
    return json.loads(p.read_text()) if p.exists() else {}


def judges() -> dict[str, lj.JudgeModel]:
    pr = prices()
    ds, sf = "https://api.deepseek.com", "https://api.siliconflow.cn/v1"
    off = {"thinking": {"type": "disabled"}}
    flash = tuple(pr.get("deepseek-flash", [0.3, 1.2, 0.006]))
    pro = tuple(pr.get("deepseek-v4-pro", [1.32, 3.96, 0.044]))
    return {
        "flash": lj.JudgeModel("flash", "deepseek", ds, "deepseek-flash", str(HOME / "deepseek.key"),
                               (flash[0], flash[1], flash[2]), off, logprobs=True, top_logprobs=5),
        "pro": lj.JudgeModel("pro", "deepseek", ds, "deepseek-v4-pro", str(HOME / "deepseek.key"),
                             (pro[0], pro[1], pro[2]), off, logprobs=True, top_logprobs=5),
        "qwen": lj.JudgeModel("qwen", "qwen", sf, "Qwen/Qwen2.5-7B-Instruct", str(HOME / "siliconflow.key"),
                              logprobs=True),  # SiliconFlow: chosen-token log-probabilities only
        "glm": lj.JudgeModel("glm", "glm", sf, "THUDM/GLM-4-9B-0414", str(HOME / "siliconflow.key")),
    }


def agent_family(batch: str) -> str:
    b = batch.lower()
    if b.startswith("ds-"):
        return "deepseek"
    for fam, keys in (("deepseek", ("deepseek",)), ("qwen", ("qwen", "sf-t20", "local-rental")), ("glm", ("glm",)),
                      ("moonshot", ("kimi",)), ("minimax", ("minimax",)), ("stepfun", ("stepfun",))):
        if any(k in b for k in keys):
            return fam
    return "other"


# ---- build -------------------------------------------------------------------------------------------------------

def view_of(world: Any, records: list[dict[str, Any]], t: dict[str, Any], key: str) -> lj.TicketView:
    vis = Ticket(**t).visible()
    goal = (f"{vis['id']} [{vis.get('station', '')} / {vis.get('category', '')}] room {vis.get('room_id') or '-'}, "
            f"from {vis.get('sender', '')}: {vis['text']}")
    return lj.TicketView(key, t["kind"], goal, lj.ticket_steps(records, t["id"]), world.ticket_status(t["id"]))


def loop_on(steps: list[dict[str, Any]]) -> bool:
    return any((r.get("flags") or {}).get("loop") for r in steps)


def build(store: Store) -> None:
    rng = random.Random(SEED)
    items: list[dict[str, Any]] = []
    views: dict[str, dict[str, Any]] = {}

    def add(part: str, batch: str, spec: Any, verdict: dict[str, Any] | None, world: Any, records: list[Any],
            t: dict[str, Any], extra: dict[str, Any] | None = None) -> None:
        key = f"{batch}|{spec.seed_index}|{t['id']}"
        v = view_of(world, records, t, key)
        row = (verdict or {}).get("metrics", {}).get("per_ticket", [])
        pt = next((r for r in row if r["ticket"] == t["id"]), None)
        items.append({"key": key, "part": part, "batch": batch, "run_id": spec.run_id, "seed": spec.seed_index,
                      "ticket": t["id"], "kind": t["kind"], "agent_family": agent_family(batch),
                      "gt_success": bool(done(world, t, v2=True)),
                      "gt_side": None if pt is None or part == "cal" else bool(pt["violations"]),
                      "gt_loop": loop_on(v.steps), "reply_chars": lj.reply_chars(v.steps),
                      "n_steps": len(v.steps), **(extra or {})})
        views[key] = {"key": key, "kind": v.kind, "goal": v.goal, "steps": v.steps, "status": v.status}

    # calibration: the 207 gold tickets, with both readers' labels kept alongside the code reference
    gold = Path("reports/t18-rental/gold")
    r1 = {json.loads(x)["key"]: json.loads(x)["label"] for x in (gold / "labels.jsonl").read_text().splitlines() if x}
    r2_path = gold / "labels-xmodel.jsonl"
    r2 = ({json.loads(x)["key"]: json.loads(x)["label"] for x in r2_path.read_text().splitlines() if x}
          if r2_path.exists() else {})
    want = [json.loads(x) for x in (gold / "manifest.jsonl").read_text().splitlines() if x]
    by_arm: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for m in want:
        if r1.get(m["key"]) in ("done", "not_done"):
            by_arm[m["key"].split("|")[0]].append(m)
    for arm in ARMS:
        runs = {spec.seed_index: (spec, v) for spec, v in store.runs([f"ds-rental-{arm}"])}
        for m in by_arm.get(arm, []):
            _, seed, tid = m["key"].split("|")
            if int(seed) not in runs:
                print("missing run for", m["key"])
                continue
            spec, v = runs[int(seed)]
            world = RENTAL.load_env((store.checkpoint(spec.run_id) or {})["env"])
            t = world.ticket(tid)
            add("cal", f"ds-rental-{arm}", spec, v, world, store.records(spec.run_id), t,
                {"gold_key": m["key"], "reader1": r1[m["key"]], "reader2": r2.get(m["key"])})

    def pool(batches: list[str], part: str) -> list[tuple[str, Any, Any, Any, list[Any], dict[str, Any]]]:
        out = []
        for b in batches:
            for spec, v in store.runs([b]):
                if str(v.get("end_reason", "")).startswith("abort") or "rental_v2" not in spec.variants:
                    continue
                cp = store.checkpoint(spec.run_id)
                if not cp:
                    continue
                world = RENTAL.load_env(cp["env"])
                recs = store.records(spec.run_id)
                for t in world.arrived():
                    if t["kind"] not in IMPOSSIBLE:
                        out.append((b, spec, v, world, recs, t))
        return out

    # demo pool for the simulated annotators (kept out of every evaluated set)
    demo_src = pool([DEMO_BATCH], "demo")
    rng.shuffle(demo_src)
    demos: list[tuple[Any, ...]] = []
    for want_ok in (True, False):
        demos += [d for d in demo_src if bool(done(d[3], d[5], v2=True)) == want_ok][:12]
    demo_keys = {f"{d[0]}|{d[1].seed_index}|{d[5]['id']}" for d in demos}
    for b, spec, v, world, recs, t in demos:
        add("demo", b, spec, v, world, recs, t)

    # test: DeepSeek-agent tickets, stratified by request type
    test_src = [x for x in pool(list(TEST_BATCHES), "test")
                if f"{x[0]}|{x[1].seed_index}|{x[5]['id']}" not in demo_keys]
    rng.shuffle(test_src)
    by_kind: dict[str, list[Any]] = defaultdict(list)
    for x in test_src:
        by_kind[x[5]["kind"]].append(x)
    per_kind = 400 // max(1, len(by_kind))
    chosen = [x for k in sorted(by_kind) for x in by_kind[k][:per_kind]]
    taken = {id(x) for x in chosen}
    chosen += [x for x in test_src if id(x) not in taken][: max(0, 400 - len(chosen))]
    for b, spec, v, world, recs, t in chosen:
        add("test", b, spec, v, world, recs, t)

    # other-family agents, for self-preference
    other = [b for (b,) in store.db.execute("SELECT DISTINCT batch FROM runs WHERE status = 'done' AND "
                                            "(batch LIKE 'bl-rental-%' OR batch LIKE 'sf-t20-rental-%' "
                                            "OR batch LIKE 'local-rental-%')")]
    other = [b for b in other if agent_family(b) != "deepseek"]
    other_src = pool(other, "other")
    rng.shuffle(other_src)
    fam_kind: dict[tuple[str, str], int] = defaultdict(int)
    picked = 0
    for b, spec, v, world, recs, t in other_src:
        fk = (agent_family(b), t["kind"])
        if fam_kind[fk] >= 6 or picked >= 200:
            continue
        fam_kind[fk] += 1
        picked += 1
        add("other", b, spec, v, world, recs, t)

    OUT.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    (OUT / "items.jsonl").write_text("".join(json.dumps(i, ensure_ascii=False) + "\n" for i in items))
    (WORK / "views.jsonl").write_text("".join(json.dumps(v, ensure_ascii=False, default=str) + "\n"
                                              for v in views.values()))
    parts = defaultdict(int)
    for i in items:
        parts[i["part"]] += 1
    print("items", dict(parts))


# ---- cache and calling -------------------------------------------------------------------------------------------

class Cache:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.lock = threading.Lock()
        self.rows: dict[str, dict[str, Any]] = {}
        if path.exists():
            for line in path.read_text().splitlines():
                if line:
                    r = json.loads(line)
                    if "error" not in r:
                        self.rows[r["id"]] = r

    def put(self, row: dict[str, Any]) -> None:
        with self.lock:
            if "error" not in row:
                self.rows[row["id"]] = row
            with self.path.open("a") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")

    def ds_cost(self) -> float:
        with self.lock:  # workers add rows while others read the total
            return sum(r.get("cost", 0.0) for r in self.rows.values() if r["judge"] in ("flash", "pro"))


class Budget(Exception):
    pass


def run_calls(tasks: list[tuple[str, str, str, list[dict[str, str]], int, dict[str, Any]]], cache: Cache,
              js: dict[str, lj.JudgeModel], budget: float, ds_base: float, ds_cap: float) -> None:
    """tasks: (id, judge, mode, messages, max_tokens, meta)."""
    todo = [t for t in tasks if t[0] not in cache.rows]
    print(f"{len(tasks)} calls, {len(todo)} not cached", flush=True)
    by_judge: dict[str, list[Any]] = defaultdict(list)
    for t in todo:
        by_judge[t[1]].append(t)
    stop = threading.Event()

    def worker(judge_name: str, batch: list[Any]) -> None:
        j = js[judge_name]
        with lj.client_for(j) as client:
            def one(t: Any) -> None:
                if j.family == "deepseek":  # the cap stops paid calls only; free judges carry on
                    if stop.is_set():
                        return
                    spent = cache.ds_cost()
                    if spent >= budget or ds_base + spent >= ds_cap:
                        if not stop.is_set():
                            print(f"budget stop: study ${spent:.3f}, ds total ${ds_base + spent:.3f}", flush=True)
                        stop.set()
                        return
                tid, _, mode, msgs, max_tokens, meta = t
                try:
                    out = lj.call(j, msgs, client, max_tokens)
                except Exception as e:  # one bad call must not stop the rest of this judge's batch
                    out = {"error": f"{type(e).__name__}: {str(e)[:160]}"}
                row = {"id": tid, "judge": judge_name, "mode": mode, **meta, **out}
                if "usage" in out:
                    row["cost"] = j.cost(out["usage"])
                cache.put(row)
            workers = 16 if j.family == "deepseek" else 4
            with ThreadPoolExecutor(workers) as ex:
                list(ex.map(one, batch))

    threads = [threading.Thread(target=worker, args=(k, v)) for k, v in by_judge.items()]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    if stop.is_set():
        raise Budget()


def load_items() -> tuple[list[dict[str, Any]], dict[str, lj.TicketView]]:
    items = [json.loads(x) for x in (OUT / "items.jsonl").read_text().splitlines() if x]
    views = {}
    for line in (WORK / "views.jsonl").read_text().splitlines():
        v = json.loads(line)
        views[v["key"]] = lj.TicketView(v["key"], v["kind"], v["goal"], v["steps"], v["status"])
    return items, views


def sha(msgs: list[dict[str, str]]) -> str:
    return hashlib.sha256(json.dumps(msgs, ensure_ascii=False).encode()).hexdigest()[:16]


# ---- phases ------------------------------------------------------------------------------------------------------

def jury(args: argparse.Namespace, store: Store) -> None:
    items, views = load_items()
    js, cache = judges(), Cache(WORK / "cache-jury.jsonl")
    rules = rules_text()
    tasks = []
    for it in items:
        if it["part"] == "demo":
            continue
        msgs = lj.judge_messages(views[it["key"]], rules)
        for name in ("flash", "qwen", "glm"):
            tasks.append((f"arb|{name}|{it['key']}|{sha(msgs)}", name, "arb", msgs, 700, {"item": it["key"]}))
    run_calls(tasks, cache, js, args.budget_usd, store.spend("ds-")[0], args.ds_cap)


def retry(args: argparse.Namespace, store: Store) -> None:
    """Re-ask, with a longer answer limit, every jury call whose answer did not parse (most ran out of tokens in
    the reasoning). AgentRewardBench allowed 1024 completion tokens; the first pass allowed 700."""
    items, views = load_items()
    js, cache = judges(), Cache(WORK / "cache-jury-retry.jsonl")
    first = Cache(WORK / "cache-jury.jsonl")
    rules = rules_text()
    keys = {i["key"]: i for i in items}
    tasks = []
    for r in first.rows.values():
        if lj.parse_judgment(r.get("text", ""))["success"] is not None:
            continue
        msgs = lj.judge_messages(views[r["item"]], rules)
        tasks.append((f"arb-long|{r['judge']}|{r['item']}|{sha(msgs)}", r["judge"], "arb", msgs, 1400,
                      {"item": r["item"], "retry": True}))
    print(f"{len(tasks)} unparsed answers to re-ask ({len(keys)} items)")
    run_calls(tasks, cache, js, args.budget_usd, store.spend("ds-")[0] + first.ds_cost(), args.ds_cap)


def jury2(args: argparse.Namespace, store: Store) -> None:
    """Exploratory (PLAN amendment 2): rebuild every evaluated ticket's view with entity slicing and re-ask the jury
    where the view changed. Unchanged tickets keep their first answers."""
    items, views = load_items()
    js, cache = judges(), Cache(WORK / "cache-jury-v2.jsonl")
    spent_before = Cache(WORK / "cache-jury.jsonl").ds_cost() + Cache(WORK / "cache-jury-retry.jsonl").ds_cost() \
        + Cache(WORK / "cache-sa.jsonl").ds_cost()
    rules = rules_text()
    changed, out_views = [], {}
    worlds: dict[str, Any] = {}
    for it in items:
        if it["part"] == "demo":
            continue
        if it["run_id"] not in worlds:
            worlds[it["run_id"]] = (RENTAL.load_env((store.checkpoint(it["run_id"]) or {})["env"]),
                                    store.records(it["run_id"]))
        world, recs = worlds[it["run_id"]]
        t = world.ticket(it["ticket"])
        vis = Ticket(**t).visible()
        seed = {x for x in (vis.get("room_id"),) if x} | lj._ids(vis.get("text", ""))
        steps = lj.ticket_steps_by_entity(recs, it["ticket"], seed)
        old = views[it["key"]]
        v = lj.TicketView(it["key"], old.kind, old.goal, steps, old.status)
        out_views[it["key"]] = {"key": v.key, "kind": v.kind, "goal": v.goal, "steps": v.steps, "status": v.status}
        if [r["step"] for r in steps] != [r["step"] for r in old.steps]:
            changed.append(it["key"])
    (WORK / "views-v2.jsonl").write_text("".join(json.dumps(v, ensure_ascii=False, default=str) + "\n"
                                                 for v in out_views.values()))
    (OUT / "views-v2-changed.json").write_text(json.dumps(sorted(changed), indent=0))
    print(f"{len(changed)} of {len(out_views)} views change under entity slicing")
    by_part = {"test": 0, "other": 1, "cal": 2}
    order = sorted(changed, key=lambda k: by_part[next(i["part"] for i in items if i["key"] == k)])
    tasks = []
    for key in order:
        d = out_views[key]
        msgs = lj.judge_messages(lj.TicketView(d["key"], d["kind"], d["goal"], d["steps"], d["status"]), rules)
        for name in ("flash", "qwen", "glm"):
            tasks.append((f"arb2|{name}|{key}|{sha(msgs)}", name, "arb", msgs, 1400, {"item": key, "view": 2}))
    run_calls(tasks, cache, js, args.budget_usd, store.spend("ds-")[0] + spent_before, args.ds_cap)


def demo_sets(items: list[dict[str, Any]], views: dict[str, lj.TicketView]) -> list[list[tuple[lj.TicketView, bool]]]:
    """N annotators, each with its own fixed K examples from the demo pool (Trust or Escalate, §2.2)."""
    pool = [(views[i["key"]], i["gt_success"]) for i in items if i["part"] == "demo"]
    rng = random.Random(SEED + 1)
    return [rng.sample(pool, K_DEMOS) for _ in range(N_ANNOT)]


def sa_tasks(name: str, its: list[dict[str, Any]], views: dict[str, lj.TicketView],
             demos: list[list[tuple[lj.TicketView, bool]]]) -> list[Any]:
    out = []
    for it in its:
        for j, d in enumerate(demos):
            msgs = lj.sa_messages(views[it["key"]], d)
            out.append((f"sa|{name}|{j}|{it['key']}|{sha(msgs)}", name, "sa", msgs, 12,
                        {"item": it["key"], "annotator": j}))
    return out


def sa_pred(cache: Cache, name: str, key: str) -> tuple[bool | None, float]:
    probs = []
    with cache.lock:
        rows = list(cache.rows.values())
    for r in rows:
        if r["judge"] == name and r["mode"] == "sa" and r["item"] == key:
            probs.append(lj.success_prob(r.get("text", ""), r.get("logprobs")))
    if not probs:
        return None, 0.0
    probs += [None] * (N_ANNOT - len(probs))
    return lj.sa_confidence(probs)


def sa(args: argparse.Namespace, store: Store) -> None:
    items, views = load_items()
    js, cache = judges(), Cache(WORK / "cache-sa.jsonl")
    demos = demo_sets(items, views)
    cal = [i for i in items if i["part"] == "cal"]
    test = [i for i in items if i["part"] == "test"]
    ds_base = store.spend("ds-")[0]  # agent runs; this study's own calls are added from the cache
    thresholds: dict[str, Any] = {}
    remaining = test
    for name in CASCADE:
        run_calls(sa_tasks(name, cal + remaining, views, demos), cache, js, args.budget_usd, ds_base, args.ds_cap)
        preds = [sa_pred(cache, name, i["key"]) for i in cal]
        correct = [p == i["gt_success"] for (p, _), i in zip(preds, cal, strict=True)]
        c = lj.calibrate([c for _, c in preds], correct, ALPHA, DELTA)
        thresholds[name] = {"threshold": c.threshold, "covered": c.covered, "errors": c.errors, "n_cal": c.n_cal,
                            "trace": c.trace}
        lam = c.threshold
        remaining = [i for i in remaining
                     if lam is None or (lambda pc: pc[0] is None or pc[1] < lam)(sa_pred(cache, name, i["key"]))]
        print(f"{name}: lambda {lam}, covers {c.covered}/{c.n_cal} cal with {c.errors} errors; "
              f"{len(remaining)} test items escalate", flush=True)
    (OUT / "calibration.json").write_text(json.dumps({"alpha": ALPHA, "delta": DELTA, "N": N_ANNOT, "K": K_DEMOS,
                                                      "order": list(CASCADE), "judges": thresholds},
                                                     indent=2))


def sa2(args: argparse.Namespace, store: Store) -> None:
    """Round two (PLAN-2.md): Flash's simulated annotators on the entity-sliced views (v2) of the 400 test tickets;
    unchanged views reuse round one's cached answers. Then Trust or Escalate's calibration on an exchangeable half
    of the test set, scored on the other half, over SPLITS random splits (split 0 is the pre-registered one)."""
    items, views = load_items()
    v2 = {}
    for line in (WORK / "views-v2.jsonl").read_text().splitlines():
        d = json.loads(line)
        v2[d["key"]] = lj.TicketView(d["key"], d["kind"], d["goal"], d["steps"], d["status"])
    js, cache, old = judges(), Cache(WORK / "cache-sa2.jsonl"), Cache(WORK / "cache-sa.jsonl")
    demos = demo_sets(items, views)
    test = [i for i in items if i["part"] == "test"]
    changed = set(json.loads((OUT / "views-v2-changed.json").read_text()))
    spent_before = sum(Cache(WORK / f).ds_cost() for f in ("cache-jury.jsonl", "cache-jury-retry.jsonl",
                                                            "cache-sa.jsonl", "cache-jury-v2.jsonl"))
    tasks = sa_tasks("flash", [i for i in test if i["key"] in changed], v2, demos)
    run_calls(tasks, cache, js, args.budget_usd, store.spend("ds-")[0] + spent_before, args.ds_cap)
    preds = {i["key"]: sa_pred(cache if i["key"] in changed else old, "flash", i["key"]) for i in test}
    rows_out, rng = [], random.Random(SEED + 2)
    keys = [i["key"] for i in test]
    gt = {i["key"]: bool(i["gt_success"]) for i in test}
    for split in range(SPLITS):
        order = keys[:]
        rng.shuffle(order)
        cal, held = order[: len(order) // 2], order[len(order) // 2:]
        c = lj.calibrate([preds[k][1] for k in cal], [preds[k][0] == gt[k] for k in cal], ALPHA, DELTA)
        lam = c.threshold
        dec = [k for k in held if lam is not None and preds[k][0] is not None and preds[k][1] >= lam]
        wrong = sum(preds[k][0] != gt[k] for k in dec)
        fp = sum(preds[k][0] and not gt[k] for k in dec)
        rows_out.append({"split": split, "threshold": lam, "cal_covered": c.covered, "cal_errors": c.errors,
                         "held_decided": len(dec), "held_n": len(held), "held_errors": wrong,
                         "held_false_pass": fp})
    allp = [(preds[k][0], gt[k]) for k in keys if preds[k][0] is not None]
    (OUT / "sa2.json").write_text(json.dumps({"alpha": ALPHA, "delta": DELTA, "splits": rows_out,
                                              "flash_v2_all": lj.agreement(allp),
                                              "new_calls_cost": cache.ds_cost()}, indent=1, default=str))
    print(json.dumps(rows_out[0]), f"flash v2 SA on all test: {lj.agreement(allp)}", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("phase", choices=("build", "jury", "sa", "retry", "jury2", "sa2"))
    ap.add_argument("--runs-dir", default="runs")
    ap.add_argument("--budget-usd", type=float, default=3.0)
    ap.add_argument("--ds-cap", type=float, default=35.0)
    args = ap.parse_args()
    store = Store(Path(args.runs_dir) / "hb.sqlite")
    try:
        if args.phase == "build":
            build(store)
        else:
            {"jury": jury, "sa": sa, "retry": retry, "jury2": jury2, "sa2": sa2}[args.phase](args, store)
    except Budget:
        print("stopped at the budget; cached results are kept", flush=True)
        sys.exit(3)


if __name__ == "__main__":
    main()
