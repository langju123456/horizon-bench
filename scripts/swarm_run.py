"""Run swarm arms on real models (reports/swarm/PLAN.md), paired by seed with a stored single-agent batch.

    python scripts/swarm_run.py --mode merge --name ds-swarm-merge --base ds-rental-v2-code --seeds 10 \
        --api-key-file ~/.horizon-bench/deepseek.key --budget-prefix ds-swarm- --budget-usd 1.5 --total-cap 31

Each run takes the base run's seed, split, variants, model settings and prices, so the pairing is exact. Every step
is stored with a checkpoint (one record per world step: the calls of all workers in that step), then judged by the
family judge through the same verifier as any run. The key is read from a file and never stored.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from horizon_bench.env.rental_family import RENTAL
from horizon_bench.spec import RunSpec, make_run_id
from horizon_bench.store import Store
from horizon_bench.swarm import ChatClient, LLMWorker, Swarm, llm_lead
from horizon_bench.verifier import verify


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mode", choices=["naive", "merge"], required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--base", default="ds-rental-v2-code")
    ap.add_argument("--seeds", type=int, default=10, help="base seed indices 0 .. seeds-1")
    ap.add_argument("--seed-from", type=int, default=0)
    ap.add_argument("--parallel", type=int, default=4)
    ap.add_argument("--api-key-file", required=True)
    ap.add_argument("--budget-prefix", default="ds-swarm-")
    ap.add_argument("--budget-usd", type=float, default=1.5)
    ap.add_argument("--total-prefix", default="ds-")
    ap.add_argument("--total-cap", type=float, default=31.0, help="stop before the provider total passes this")
    ap.add_argument("--runs-dir", default="runs")
    ap.add_argument("--lessons", action="store_true", help="swarm PLAN-3: hand each new worker the shift's lessons")
    args = ap.parse_args()
    store = Store(Path(args.runs_dir) / "hb.sqlite")
    base = {spec.seed_index: spec for spec, _ in store.runs([args.base])}
    key = Path(args.api_key_file).expanduser().read_text().strip()
    for i in range(args.seed_from, args.seeds):
        if i not in base:
            print(f"skip seed {i}: no base run", flush=True)
            continue
        spent, total = store.spend(args.budget_prefix)[0], store.spend(args.total_prefix)[0]
        if spent >= args.budget_usd or total >= args.total_cap:
            print(f"budget reached: {args.budget_prefix}* ${spent:.4f} of ${args.budget_usd}, {args.total_prefix}* "
                  f"${total:.2f} of ${args.total_cap}; stop", flush=True)
            return
        b = base[i]
        spec = RunSpec(run_id=make_run_id(args.name, "swarm", b.tools, b.horizon, b.split, i), batch=args.name,
                       family="rental", policy="swarm", tools=b.tools, horizon=b.horizon, session_len=b.session_len,
                       seed=b.seed, split=b.split, seed_index=i, salt_sha256=b.salt_sha256, llm=b.llm,
                       prices=b.prices, variants=[*b.variants, f"swarm_{args.mode}",
                                                         *(["swarm_lessons"] if args.lessons else [])])
        if store.status(spec.run_id) == "done":
            print(f"skip {spec.run_id}: done", flush=True)
            continue
        llm = b.llm or {}
        client = ChatClient(str(llm.get("base_url")), key, timeout_s=float(llm.get("timeout_s", 300.0)))
        sw = Swarm(spec, args.mode, lambda tid, tries, s=spec, c=client: LLMWorker(s, c, tid, tries),
                   max_parallel=args.parallel, lead=llm_lead(spec, client))
        store.create_run(spec, overwrite=True)
        saved = [0]

        def save(_: dict, swarm: Swarm, run_id: str = spec.run_id, saved: list[int] = saved) -> None:
            for rec in swarm.records[saved[0]:]:
                store.save_step(run_id, rec, {"env": swarm.world.to_dict(), "tools": swarm.tb.to_dict(),
                                              "policy": {}, "run": {}})
            saved[0] = len(swarm.records)

        end = sw.run(on_step=save)
        save({}, sw)
        verdict = verify(RENTAL, spec, store.records(spec.run_id), sw.world, end)
        stats = asdict(sw.stats)
        verdict["metrics"]["swarm"] = {**{k: v for k, v in stats.items() if k not in ("results",)},
                                       "mast": sw.mast_tags(verdict["metrics"]["per_ticket"]),
                                       "results": stats["results"]}
        store.finish_run(spec.run_id, verdict)
        out = Path(args.runs_dir) / spec.run_id
        out.mkdir(parents=True, exist_ok=True)
        (out / "verdict.json").write_text(json.dumps(verdict, indent=2, ensure_ascii=False))
        m = verdict["metrics"]
        print(f"{spec.run_id}: CuP {m['tickets_cup']}/{m['tickets']}, success {verdict['success']}, critical steps "
              f"{sw.stats.critical_steps} of {sw.stats.worker_calls} calls, merges {sw.stats.merges}, conflicts "
              f"{sw.stats.conflicts_version}+{sw.stats.conflicts_replay}, ${sw.stats.cost_usd:.4f}", flush=True)


if __name__ == "__main__":
    main()
