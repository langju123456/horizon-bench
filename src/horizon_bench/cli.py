"""Command line: hb run | resume | replay | show | report."""

from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import sys
from pathlib import Path
from typing import Any, Literal

from horizon_bench import otel
from horizon_bench.agents.llm import LLMConfig
from horizon_bench.family import get_family
from horizon_bench.forgeflow_delivery import cmd_forgeflow_delivery
from horizon_bench.profiles import classify_changes, lint, profile_sha, resolve
from horizon_bench.receipt import FAULTS, STRATEGIES, initial_worker, recover, verify, write_verdict
from horizon_bench.runner import Runner, make_policy, replay
from horizon_bench.spec import RunSpec, load_salt, make_run_id, salt_hash, seeds_for
from horizon_bench.store import Store
from horizon_bench.telemetry import load_prices


def _csv(text: str) -> list[str]:
    return [x.strip() for x in text.split(",") if x.strip()]


def _tool_mode(text: str) -> Literal["bare", "rich"]:
    if text == "bare":
        return "bare"
    if text == "rich":
        return "rich"
    raise SystemExit(f"--tools must be bare or rich, got {text!r}")


def _variants(text: str, family: str) -> list[str]:
    known = get_family(family).variants
    chosen = _csv(text)
    unknown = [v for v in chosen if v not in known]
    if unknown:
        raise SystemExit(f"unknown --variant {', '.join(unknown)}; available: {', '.join(known) or 'none'}")
    return [v for v in known if v in chosen]  # canonical order, so the same set always labels the same


def _store(args: argparse.Namespace) -> Store:
    return Store(Path(args.runs_dir) / "hb.sqlite")


def _api_key(args: argparse.Namespace) -> str | None:
    key_file = getattr(args, "api_key_file", None)
    if key_file:  # read at run time, never stored in the run spec, the trace or the manifest
        return Path(key_file).expanduser().read_text().strip() or None
    return getattr(args, "api_key", None) or os.environ.get("HB_API_KEY") or os.environ.get("OPENAI_API_KEY")


def cmd_run(args: argparse.Namespace) -> int:
    family = get_family(args.family)
    annual = family.name == "annual_handoff"
    variants = _variants(args.variant or ("handoff_full" if annual else ""), family.name)
    count = args.seeds if args.seeds is not None else (2 if annual else 5)
    if annual and (args.split != "dev" or count not in (1, 2) or len(variants) != 1):
        raise SystemExit("annual_handoff has two public dev cases; select 1 or 2 seeds and one handoff variant")
    policies = _csv(args.policy or next(iter(family.policies)))
    if args.submission != "auto" and (not annual or policies != ["llm"]):
        raise SystemExit("--submission requires --family annual_handoff --policy llm")
    if args.handoff_doc != "catl" and not annual:
        raise SystemExit("--handoff-doc only applies to annual_handoff")
    run_prefix = f"{args.name}-{family.name}-{variants[0]}" if annual else args.name
    if args.handoff_doc != "catl":
        run_prefix += "-" + args.handoff_doc
    if args.submission != "auto":
        run_prefix += "-" + args.submission
    store = _store(args)
    runner = Runner(store, Path(args.runs_dir))
    salt = load_salt() if args.split == "eval" else None
    seeds = seeds_for(args.split, count, salt)
    if args.handoff_doc == "transfer":
        seeds = [seed + 2 for seed in seeds]
    if args.handoff_doc == "holdout":
        seeds = [seed + 4 for seed in seeds]
    if args.handoff_doc == "validation":
        seeds = [seed + 6 for seed in seeds]
    llm = None
    if (getattr(args, "code_preempt", False) or getattr(args, "code_schema", False)
            or getattr(args, "code_max_calls", None)) and args.action_mode != "code":
        raise SystemExit("--code-preempt, --code-schema and --code-max-calls need --action-mode code")
    if "llm" in policies:
        llm = LLMConfig(base_url=args.base_url, model=args.model, max_steps=args.max_steps,
                        max_tokens_per_call=args.max_tokens_per_call, max_total_tokens=args.max_total_tokens,
                        wall_time_s=args.wall_time, context_budget_tokens=args.context_budget,
                        keep_last_messages=args.keep_last_messages,
                        temperature=args.temperature, no_think=args.no_think,
                        tool_observation=args.tool_observation, submission=args.submission,
                        thinking=args.thinking, reasoning_effort=args.reasoning_effort,
                        extra_body=json.loads(args.extra_body) if getattr(args, "extra_body", None) else None,
                        compaction=args.compaction, micro_keep_tool_results=args.micro_keep,
                        calls_per_reply=args.calls_per_reply, cache_probe=args.cache_probe,
                        action_mode=args.action_mode, code_preempt=args.code_preempt,
                        code_schema=args.code_schema,
                        code_max_calls=getattr(args, "code_max_calls", None)).to_dict()
        if args.profile:
            prof, used = resolve(args.profile, Path(args.profile_dir))
            problems = lint(prof)
            if problems:
                raise SystemExit("profile rejected by lint: " + "; ".join(problems))
            if not used:
                raise SystemExit(f"no profile file for {args.profile!r} under {args.profile_dir}")
            llm["profile"], llm["profile_sha"] = prof.model_dump(), profile_sha(prof)
            run_prefix += f"-p{llm['profile_sha'][:8]}"
    prices = load_prices(args.prices)
    successes = total = 0
    spent = 0.0
    for policy in policies:
        for tools in _csv(args.tools):
            for horizon in [int(h) for h in _csv(args.horizon)]:
                for i, seed in enumerate(seeds):
                    if i < args.seed_from:  # another process runs the lower indices of this batch
                        continue
                    spec = RunSpec(
                        run_id=make_run_id(run_prefix, policy, tools, horizon, args.split, i), batch=args.name,
                        family=args.family, policy=policy, tools=_tool_mode(tools), horizon=horizon,
                        session_len=args.session_len,
                        seed=seed, split=args.split, seed_index=i, salt_sha256=salt_hash(salt) if salt else None,
                        llm=llm if policy == "llm" else None, prices=prices, variants=variants)
                    status = store.status(spec.run_id)
                    if annual and status and not args.overwrite and spec != store.spec(spec.run_id):
                        raise SystemExit(f"configuration changed for {spec.run_id}; choose a new --name")
                    if status == "done" and not args.overwrite:
                        print(f"skip {spec.run_id}: done (use --overwrite to run it again)")
                        continue
                    # with --budget-prefix the cap covers every batch with that prefix, including other hb run
                    # processes writing the same store right now; without it, only this batch's runs
                    so_far = store.spend(args.budget_prefix)[0] if args.budget_prefix else spent
                    if args.budget_usd is not None and so_far >= args.budget_usd:
                        scope = f"batches {args.budget_prefix}*" if args.budget_prefix else "this batch"
                        print(f"budget reached: ${so_far:.4f} of ${args.budget_usd:.2f} ({scope}); {spec.run_id} "
                              "and the rest of this batch were not started", flush=True)
                        print(f"{successes}/{total} runs succeeded")
                        return 3
                    if status == "running" and not args.overwrite:
                        print(f"resume {spec.run_id}: it was interrupted", flush=True)
                        stored = store.spec(spec.run_id)
                        v = runner.resume(spec.run_id, make_policy(stored, api_key=_api_key(args)))
                    else:
                        v = runner.start(spec, make_policy(spec, api_key=_api_key(args)), overwrite=args.overwrite)
                    successes, total = successes + v["success"], total + 1
                    spent += float((v.get("usage") or {}).get("cost_usd", 0.0))
                    lost = v["onset_step"] is not None
                    onset = f"onset {v['onset_cause']}@{v['onset_step']}" if lost else "in control"
                    status = "ok  " if v["success"] else "FAIL"
                    failed = ",".join(v["failed"]) or "-"
                    print(f"{status} {spec.run_id}  end={v['end_reason']}  {onset}  failed={failed}", flush=True)
    if total:
        print(f"{successes}/{total} runs succeeded" + (f", ${spent:.4f} spent" if spent else ""))
    return 0


def cmd_request(args: argparse.Namespace) -> int:
    """Rebuild the model requests of a run from its session events and check each against its recorded hash."""
    from horizon_bench.events import rebuild

    store = _store(args)
    events = store.events(args.run_id)
    if not events:
        print("no session events for this run: it made no model call, or it predates the event log")
        return 1
    requests = rebuild(events)
    hashes = {r["step"]: r.get("request_sha256") for r in store.records(args.run_id)}
    if args.step is None:
        bad = [r.step for r in requests if not r.ok or hashes.get(r.step) not in (None, r.recorded_sha256)]
        print(f"{len(requests) - len(bad)}/{len(requests)} model requests rebuilt exactly from {len(events)} events"
              + (f"; mismatch at steps {bad}" if bad else ""))
        return 1 if bad else 0
    found = [r for r in requests if r.step == args.step]
    if not found:
        print(f"no model request at step {args.step} (steps with a request: "
              f"{[r.step for r in requests][:20]}{' ...' if len(requests) > 20 else ''})")
        return 1
    for r in found:
        roles: dict[str, int] = {}
        for m in r.payload["messages"]:
            roles[m["role"]] = roles.get(m["role"], 0) + 1
        print(json.dumps({"step": r.step, "match": r.ok, "sha256_recorded": r.recorded_sha256,
                          "sha256_rebuilt": r.rebuilt_sha256, "messages": len(r.payload["messages"]), "roles": roles,
                          "tools": len(r.payload["tools"]),
                          "params": {k: v for k, v in r.payload.items() if k not in ("messages", "tools")}},
                         ensure_ascii=False, indent=2))
        if args.dump:
            print(json.dumps(r.payload, ensure_ascii=False, indent=2))
    return 0 if all(r.ok for r in found) else 1


def cmd_compare(args: argparse.Namespace) -> int:
    from horizon_bench.compare import compare

    seeds = None
    if args.seeds:
        lo, _, hi = args.seeds.partition(":")
        seeds = (int(lo), int(hi))
    text = compare(_store(args), args.base, args.arm, alpha=args.alpha, resamples=args.resamples, seeds=seeds)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text + "\n")
        print(f"wrote {args.out}")
    else:
        print(text)
    return 0


def cmd_profile(args: argparse.Namespace) -> int:
    prof, used = resolve(args.key, Path(args.profile_dir))
    print(json.dumps({"key": args.key, "files": used, "sha256": profile_sha(prof), "lint": lint(prof),
                      "changes": classify_changes(prof), "profile": prof.model_dump()}, indent=2))
    return 1 if lint(prof) else 0


def cmd_tune(args: argparse.Namespace) -> int:
    import shlex

    from horizon_bench.tune import TuneConfig, chat_proposer, subprocess_runner, tune

    key = _api_key(args)
    if not key:
        raise SystemExit("hb tune needs --api-key-file (or HB_API_KEY) for the proposer")
    cfg = TuneConfig(name=args.name, out=Path(args.out or f"reports/t11-profiles/tune/{args.name}"),
                     dev_seeds=args.dev_seeds, verify_runs=args.verify_runs, max_iters=args.max_iters,
                     budget_usd=args.budget_usd, spend_prefix=args.spend_prefix, base_key=args.base_profile,
                     base_dir=Path(args.profile_dir), rule=args.rule, base_batch=args.base_batch)
    final = tune(cfg, _store(args), chat_proposer(args.proposer_base_url, args.proposer_model, key),
                 subprocess_runner(shlex.split(args.run_args), lanes=args.lanes, runs_dir=args.runs_dir))
    print(json.dumps(final.model_dump(exclude_defaults=True), indent=2))
    return 0


def cmd_cases(args: argparse.Namespace) -> int:
    from horizon_bench.cases import extract

    text = extract(_store(args), args.batch, Path(args.out), set(args.kind) or None, args.limit_per_kind)
    print(text.split("\n\n| case |")[0])
    return 0


def cmd_regress(args: argparse.Namespace) -> int:
    from horizon_bench.regress import load_suite, run_suite

    use = dict(u.split("=", 1) for u in args.use)
    text, code = run_suite(_store(args), load_suite(Path(args.suite)), Path(args.baseline), tag=args.tag, use=use,
                           set_baseline=args.set_baseline, resamples=args.resamples)
    print(text)
    return code


def cmd_spend(args: argparse.Namespace) -> int:
    total, runs = _store(args).spend(args.prefix)
    print(f"{total:.6f}" if args.raw else f"${total:.4f} over {runs} runs in batches starting with {args.prefix!r}")
    return 0


def cmd_power(args: argparse.Namespace) -> int:
    from horizon_bench.stats import n_per_arm

    n = n_per_arm(args.p_base, args.p_arm, alpha=args.alpha, power=args.power)
    print(f"{n} seeds per arm to tell {args.p_base:.2f} from {args.p_arm:.2f} "
          f"(two-sided alpha {args.alpha}, power {args.power}; unpaired formula, an upper bound for a paired design)")
    return 0


def cmd_resume(args: argparse.Namespace) -> int:
    store = _store(args)
    spec = store.spec(args.run_id)
    v = Runner(store, Path(args.runs_dir)).resume(args.run_id, make_policy(spec, api_key=_api_key(args)))
    print(json.dumps({k: v[k] for k in ("run_id", "success", "failed", "onset_step", "onset_cause")}))
    return 0


def cmd_replay(args: argparse.Namespace) -> int:
    result = replay(_store(args), args.run_id)
    print(json.dumps(result, indent=2))
    return 0 if result["ok"] else 1


def cmd_branch(args: argparse.Namespace) -> int:
    from horizon_bench.branch import branch

    v = branch(_store(args), args.run_id, args.at, args.policy, args.extra_steps)
    m = v.get("metrics") or {}
    out = {"run_id": args.run_id, "at": args.at, "policy": args.policy, "extra_steps": args.extra_steps,
           "success": v.get("success"), "failed": v.get("failed"),
           **{k: m[k] for k in ("tickets", "tickets_done", "tickets_cup") if k in m}}
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    store = _store(args)
    if args.step is None:
        print(json.dumps(store.verdict(args.run_id) or {"status": store.status(args.run_id)}, indent=2))
        return 0
    rec = next((r for r in store.records(args.run_id) if r["step"] == args.step), None)
    if rec is None:
        print(f"no step {args.step} in {args.run_id}", file=sys.stderr)
        return 1
    print(json.dumps(rec, indent=2))
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    from horizon_bench.report import build_report

    out = build_report(_store(args), args.batch or [args.name], args.name, Path(args.reports_dir))
    print(f"wrote {out / 'report.md'}")
    return 0


def cmd_receipt_worker(args: argparse.Namespace) -> int:
    client, inbox = Path(args.client_db), Path(args.inbox_db)
    if args.recover:
        recover(client, inbox, args.strategy)
    else:
        initial_worker(client, inbox, args.fault, args.crash)
    return 0


def cmd_receipt_experiment(args: argparse.Namespace) -> int:
    """Run D001's fixed 4 x 3 matrix without exposing a fault to a strategy."""
    out = Path(args.output)
    if out.exists():
        print(f"refusing to overwrite existing experiment directory: {out}", file=sys.stderr)
        return 2
    out.mkdir(parents=True)
    rows: list[dict[str, Any]] = []
    base = [sys.executable, "-m", "horizon_bench.cli"]
    for fault in FAULTS:
        for strategy in STRATEGIES:
            cell = out / f"{strategy}--{fault}"
            cell.mkdir()
            client, inbox = cell / "client.sqlite", cell / "inbox.sqlite"
            initial = [*base, "receipt-worker", "--client-db", str(client), "--inbox-db", str(inbox), "--fault", fault]
            crash_requested = fault == "receipt_lost_crash"
            if crash_requested:
                initial.append("--crash")
            first = subprocess.run(initial, capture_output=True, text=True)
            measured = first.returncode == -signal.SIGKILL
            # A new process is the recovery boundary. For the first two faults, this is also deliberately
            # separate from the simulated timeout-producing process.
            second = subprocess.run(
                [
                    *base,
                    "receipt-worker",
                    "--client-db",
                    str(client),
                    "--inbox-db",
                    str(inbox),
                    "--strategy",
                    strategy,
                    "--recover",
                ],
                capture_output=True,
                text=True,
            )
            verdict = verify(client, inbox, strategy, fault, first.returncode, measured, second.returncode)
            write_verdict(cell / "verdict.json", verdict)
            (cell / "process.json").write_text(
                json.dumps(
                    {
                        "initial_returncode": first.returncode,
                        "recovery_returncode": second.returncode,
                        "process_measured": measured,
                        "infrastructure_ok": verdict.infrastructure_ok,
                        "observation": {
                            "ack": "normal acknowledgement",
                            "request_lost": "simulated timeout before the inbox write",
                            "receipt_lost_crash": "inbox write followed by intended SIGKILL",
                        }[fault],
                    },
                    ensure_ascii=False,
                    indent=2,
                )
                + "\n"
            )
            rows.append(
                {
                    "strategy": strategy,
                    "fault": fault,
                    "success": verdict.success,
                    "target_receipts": verdict.target_receipts,
                    "local_status": verdict.local_status,
                    "initial_returncode": first.returncode,
                    "process_measured": measured,
                    "infrastructure_ok": verdict.infrastructure_ok,
                }
            )
            # SQLite files are execution scratch space. Stable JSON is the check-in evidence, not a live database.
            for db_path in (client, inbox):
                for suffix in ("", "-wal", "-shm"):
                    (Path(str(db_path) + suffix)).unlink(missing_ok=True)
    manifest = {
        "matrix": "4 strategies x 3 faults",
        "rows": rows,
        "acceptance": (
            "expected process exits, exactly one expected payload/version/digest in inbox, and local completed"
        ),
    }
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    lines = [
        "# D001 收件回执实验",
        "",
        "命令：`hb receipt-experiment --output <新目录>`。每格的 `verdict.json` 和 `process.json` "
        "是稳定原始证据；SQLite/WAL 只在运行时存在。",
        "",
        "| 策略 | 故障 | 目标收件数 | 本地状态 | 成功 | 初始进程 |",
        "|---|---|---:|---|---:|---:|",
    ]
    for row in rows:
        lines.append(
            f"| {row['strategy']} | {row['fault']} | {row['target_receipts']} | {row['local_status']} | "
            f"{'是' if row['success'] else '否'} | {row['initial_returncode']} |"
        )
    (out / "README.zh.md").write_text("\n".join(lines) + "\n")
    print(f"wrote {out / 'README.zh.md'}")
    return 0 if all(row["infrastructure_ok"] for row in rows) else 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="hb", description="Agent test bench for reactor shifts and report handoffs.")
    p.add_argument("--runs-dir", default="runs", help="where hb.sqlite and per-run traces live")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="run one or more policies over a seed set")
    r.add_argument("--policy", help="family policy or llm; defaults to pid for reactor, catalog for "
                   "annual_handoff, careful for rental, oracle for quant_factor")
    r.add_argument("--tools", default="rich", help="comma list of bare,rich")
    r.add_argument("--horizon", default="120", help="comma list of horizons in steps")
    r.add_argument("--seeds", type=int, help="number of seeds; reactor defaults to five, annual_handoff to two")
    r.add_argument("--split", choices=["dev", "eval"], default="dev")
    r.add_argument("--seed-from", type=int, default=0,
                   help="start at this seed index, so two processes can run disjoint parts of one batch")
    r.add_argument("--name", default="default", help="batch name, used by `hb report`")
    r.add_argument("--family", choices=["reactor", "annual_handoff", "rental", "quant_factor"], default="reactor")
    r.add_argument("--handoff-doc", choices=["catl", "transfer", "holdout", "validation"], default="catl",
                   help="choose CATL, the second public document, the archived invalid D008 case, or D009 validation")
    r.add_argument("--submission", choices=["auto", "fields", "evidence", "grounded", "reminder", "task_tools"],
                   default="auto",
                   help="annual handoff only: compare how the model sees or is reminded of the final submission")
    r.add_argument("--session-len", type=int, default=40)
    r.add_argument("--variant", default="",
                   help="comma list of opt-in levers recorded in the run spec: ctx_rule (control procedure in "
                        "the prompt), tool_hint (deviation/trend/hint in temperature readings), guard "
                        "(the harness refuses out-of-order actions)")
    r.add_argument("--overwrite", action="store_true")
    d = LLMConfig()
    r.add_argument("--model", default=d.model)
    r.add_argument("--base-url", default=d.base_url)
    r.add_argument("--api-key", default=None, help="else $HB_API_KEY / $OPENAI_API_KEY; never stored")
    r.add_argument("--max-steps", type=int, default=d.max_steps)
    r.add_argument("--max-tokens-per-call", type=int, default=d.max_tokens_per_call)
    r.add_argument("--max-total-tokens", type=int, default=d.max_total_tokens)
    r.add_argument("--wall-time", type=float, default=d.wall_time_s, help="seconds of model time per run")
    r.add_argument("--context-budget", type=int, default=d.context_budget_tokens)
    r.add_argument("--keep-last-messages", type=int, default=d.keep_last_messages,
                   help="messages the rolling window keeps when it trims (fewer: rarer trims, less recent context)")
    r.add_argument("--temperature", type=float, default=d.temperature)
    r.add_argument("--tool-observation", choices=["escaped", "unicode", "business"], default="escaped",
                   help="how the model reads tool results; recorded tool evidence is always preserved")
    r.add_argument("--no-think", action="store_true",
                   help="Qwen3 only: add the /no_think switch (recorded in the run spec)")
    r.add_argument("--thinking", choices=["auto", "enabled", "disabled"], default="auto",
                   help='send {"thinking": {"type": ...}} (DeepSeek); auto sends nothing (server default)')
    r.add_argument("--reasoning-effort", default=None, help="sent as-is when set (DeepSeek: low, high, max)")
    r.add_argument("--extra-body", default=None,
                   help='JSON merged into every model request, e.g. {"enable_thinking": false} (Qwen3, Bailian)')
    r.add_argument("--api-key-file", default=None, help="read the key from this file at run time; never stored")
    r.add_argument("--prices", default=None,
                   help='JSON {"model": [usd_per_1M_in, usd_per_1M_out(, usd_per_1M_cache_hit_in)]}')
    r.add_argument("--budget-usd", type=float, default=None,
                   help="stop starting new runs in this batch once the runs so far have cost this much")
    r.add_argument("--compaction", choices=["window", "micro", "summary"], default=d.compaction,
                   help="what happens when the context is over budget (see horizon_bench.compaction)")
    r.add_argument("--micro-keep", type=int, default=d.micro_keep_tool_results,
                   help="micro compaction: the newest K tool results keep their text")
    r.add_argument("--calls-per-reply", type=int, default=None,
                   help="run at most this many tool calls of one model reply; the rest are answered 'not run'")
    r.add_argument("--profile", default=None, help="T11: a harness profile key, provider or provider:model")
    r.add_argument("--profile-dir", default="profiles")
    r.add_argument("--cache-probe", choices=["none", "ts-prefix", "ts-suffix", "tool-shuffle"], default="none",
                   help="T1: change each request in one way to measure the provider's prefix cache (probes.py)")
    r.add_argument("--action-mode", choices=["json", "code"], default="json",
                   help="code: the model writes a Python program per turn, each tool call in it one step (codeact.py)")
    r.add_argument("--code-preempt", action="store_true",
                   help="code mode: stop a running program when a harness notice or a new alarm arrives")
    r.add_argument("--code-schema", action="store_true",
                   help="code mode: show each tool parameter's type (nested objects, enums) in the function list")
    r.add_argument("--code-max-calls", type=int, default=None,
                   help="code mode: tool calls one program may make (default codeact.MAX_CALLS = 10)")
    r.add_argument("--budget-prefix", default=None,
                   help="count --budget-usd over every batch starting with this prefix (shared by parallel cells)")
    _otel_args(r)
    r.set_defaults(fn=cmd_run)

    q = sub.add_parser("request", help="rebuild a run's model requests from its session events and verify them")
    q.add_argument("run_id")
    q.add_argument("--step", type=int, default=None, help="show the request at this step; default: verify all")
    q.add_argument("--dump", action="store_true", help="with --step: print the whole rebuilt request")
    q.set_defaults(fn=cmd_request)

    c = sub.add_parser("compare", help="a base batch against arm batches, paired by seed, with intervals")
    c.add_argument("--base", required=True)
    c.add_argument("--arm", action="append", required=True, help="repeatable")
    c.add_argument("--alpha", type=float, default=0.05)
    c.add_argument("--resamples", type=int, default=10_000)
    c.add_argument("--out", default=None, help="write markdown here instead of printing it")
    c.add_argument("--seeds", default=None, help="LO:HI, only seed indices LO <= i < HI (e.g. a held-out half)")
    c.set_defaults(fn=cmd_compare)

    pf = sub.add_parser("profile", help="show a resolved harness profile, its lint and its kinds of change")
    pf.add_argument("key")
    pf.add_argument("--profile-dir", default="profiles")
    pf.set_defaults(fn=cmd_profile)

    tu = sub.add_parser("tune", help="automatic profile tuning on dev seeds: propose, verify, keep or roll back")
    tu.add_argument("--name", required=True, help="batch prefix of every run the loop makes")
    tu.add_argument("--run-args", required=True,
                    help="the hb run arguments of the cell, as one string (model, base URL, key file, variants...)")
    tu.add_argument("--base-profile", default=None, help="start from this profile key (default: empty)")
    tu.add_argument("--profile-dir", default="profiles")
    tu.add_argument("--out", default=None, help="default reports/t11-profiles/tune/<name>")
    tu.add_argument("--dev-seeds", type=int, default=20)
    tu.add_argument("--verify-runs", type=int, default=3, help="runs per targeted seed a fix must pass")
    tu.add_argument("--max-iters", type=int, default=4)
    tu.add_argument("--budget-usd", type=float, default=14.0, help="stop once --spend-prefix runs cost this much")
    tu.add_argument("--spend-prefix", default="ds-")
    tu.add_argument("--lanes", type=int, default=4)
    tu.add_argument("--rule", choices=["dev", "targets"], default="dev", help="how a candidate is kept (tune.py)")
    tu.add_argument("--base-batch", default=None, help="an existing dev run of the starting profile, as iteration 0")
    tu.add_argument("--proposer-model", default="deepseek-flash")
    tu.add_argument("--proposer-base-url", default="https://api.deepseek.com")
    tu.add_argument("--api-key-file", default=None)
    tu.set_defaults(fn=cmd_tune)

    cs = sub.add_parser("cases", help="failure candidates from finished runs, one markdown file each, to attribute")
    cs.add_argument("--batch", action="append", required=True, help="repeatable")
    cs.add_argument("--out", default="cases")
    cs.add_argument("--kind", action="append", default=[], help="only these kinds (repeatable)")
    cs.add_argument("--limit-per-kind", type=int, default=None, help="write at most this many files per batch and kind")
    cs.set_defaults(fn=cmd_cases)

    rg = sub.add_parser("regress", help="a suite of outcome checks against a stored baseline; exit 1 on regression")
    rg.add_argument("--suite", default="reports/regress/suite.toml")
    rg.add_argument("--baseline", default="reports/regress/baseline.json")
    rg.add_argument("--tag", default="", help="filled into {tag} in the suite's batch names")
    rg.add_argument("--use", action="append", default=[], metavar="ITEM=BATCH", help="point one item at a batch")
    rg.add_argument("--set-baseline", action="store_true", help="store the current values as the baseline")
    rg.add_argument("--resamples", type=int, default=10_000)
    rg.set_defaults(fn=cmd_regress)

    sp = sub.add_parser("spend", help="money spent so far by all runs whose batch starts with a prefix")
    sp.add_argument("--prefix", required=True)
    sp.add_argument("--raw", action="store_true", help="print only the number (for scripts)")
    sp.set_defaults(fn=cmd_spend)

    pw = sub.add_parser("power", help="seeds per arm needed to tell two success rates apart")
    pw.add_argument("--p-base", type=float, required=True)
    pw.add_argument("--p-arm", type=float, required=True)
    pw.add_argument("--alpha", type=float, default=0.05)
    pw.add_argument("--power", type=float, default=0.8)
    pw.set_defaults(fn=cmd_power)

    ce = sub.add_parser("check-env", help="check a family's environment in four layers before scoring any agent")
    ce.add_argument("--family", required=True, choices=["reactor", "annual_handoff", "rental", "quant_factor"])
    ce.add_argument("--seeds", type=int, default=3, help="seeds 0..N-1")
    ce.add_argument("--variant", action="append", default=[], help="a variant to add to the reference run (repeatable)")
    ce.set_defaults(fn=cmd_check_env)

    s = sub.add_parser("resume", help="continue a killed run from its last checkpoint")
    s.add_argument("run_id")
    s.add_argument("--api-key", default=None)
    s.add_argument("--api-key-file", default=None)
    _otel_args(s)
    s.set_defaults(fn=cmd_resume)

    s = sub.add_parser("replay", help="re-execute a run from its trace and check it reproduces")
    s.add_argument("run_id")
    s.set_defaults(fn=cmd_replay)

    s = sub.add_parser("branch", help="keep a stored run's first K actions, continue with a scripted policy, judge it")
    s.add_argument("--run-id", required=True)
    s.add_argument("--at", type=int, required=True, help="number of recorded actions to keep (the step to branch at)")
    s.add_argument("--policy", required=True, help="a scripted policy of the run's family, e.g. careful")
    s.add_argument("--extra-steps", type=int, default=0,
                   help="steps added after the original horizon for the continuing policy (rental only)")
    s.set_defaults(fn=cmd_branch)

    s = sub.add_parser("show", help="print a run verdict, or one step with --step")
    s.add_argument("run_id")
    s.add_argument("--step", type=int, default=None)
    s.set_defaults(fn=cmd_show)

    s = sub.add_parser("report", help="write reports/<name>/report.md and charts")
    s.add_argument("--name", required=True)
    s.add_argument("--batch", action="append", help="batch to include (repeatable); default: --name")
    s.add_argument("--reports-dir", default="reports")
    s.set_defaults(fn=cmd_report)

    e = sub.add_parser("receipt-experiment", help="run D001's annual-report receipt/recovery matrix")
    e.add_argument("--output", required=True, help="new directory for raw client/inbox SQLite files and verdicts")
    e.set_defaults(fn=cmd_receipt_experiment)

    d4 = sub.add_parser("forgeflow-delivery", help="check a pinned Apple approval against five local inbox scenarios")
    d4.add_argument("--source-repo", type=Path, required=True, help="local Git checkout of ForgeFlow")
    d4.add_argument("--review-sha256", required=True)
    d4.add_argument("--source-commit", required=True)
    d4.add_argument("--output", type=Path, required=True, help="new JSON output file")
    d4.set_defaults(fn=cmd_forgeflow_delivery)

    w = sub.add_parser("receipt-worker", help=argparse.SUPPRESS)
    w.add_argument("--client-db", required=True)
    w.add_argument("--inbox-db", required=True)
    w.add_argument("--fault", choices=FAULTS, default="ack")
    w.add_argument("--strategy", choices=STRATEGIES, default="assume_success")
    w.add_argument("--crash", action="store_true")
    w.add_argument("--recover", action="store_true")
    w.set_defaults(fn=cmd_receipt_worker)
    return p



def cmd_check_env(args: argparse.Namespace) -> int:
    from horizon_bench.checkenv import check_family, render

    variants = _variants(",".join(args.variant), args.family) if args.variant else []
    checks = check_family(args.family, seeds=args.seeds, variants=variants)
    print(render(args.family, checks))
    return 0 if all(c.ok for c in checks) else 1


def _otel_args(p: argparse.ArgumentParser) -> None:
    g = p.add_argument_group("OpenTelemetry (pip install -e '.[otel]')")
    g.add_argument("--otel", action="store_true",
                   help="export a trace per run over OTLP/HTTP (standard OTEL_EXPORTER_OTLP_* variables apply)")
    g.add_argument("--otel-endpoint", default=None, help="e.g. http://localhost:4318/v1/traces (Jaeger, Phoenix)")
    g.add_argument("--otel-console", action="store_true", help="print spans to stdout instead of exporting")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if getattr(args, "otel", False) or getattr(args, "otel_console", False):
        otel.configure(args.otel_endpoint, console=args.otel_console)
    try:
        code: Any = args.fn(args)
    finally:
        otel.shutdown()  # flush batched spans before exit
    return int(code)


if __name__ == "__main__":
    raise SystemExit(main())
