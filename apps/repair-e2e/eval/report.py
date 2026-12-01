"""Tables for eval/RESULTS.md from the run files, plus the hand classification of every failed trial.

    python -m eval.report --tau eval/runs/tau-ds.jsonl --inject eval/runs/inject-ds.jsonl \
        --failures eval/failures.json --out eval/RESULTS.md

The hand-written "Reading" section of --out is kept when the tables are regenerated.
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from eval.grade import pass_hat_k_ci
from eval.tasks import MAIN, PROBES, by_id
from horizon_bench.stats import wilson

KEEP = "## Reading"


def read_text(path: str) -> str:
    """Run files may be gzipped (eval/results/*.jsonl.gz)."""
    import gzip

    if str(path).endswith(".gz"):
        with gzip.open(path, "rt") as fh:
            return fh.read()
    return Path(path).read_text()


def load(path: str | None) -> list[dict[str, Any]]:
    if not path or not Path(path).exists():
        return []
    rows = [json.loads(line) for line in read_text(path).splitlines() if line.strip()]
    last: dict[tuple, dict] = {}
    for r in rows:  # a rerun of an errored trial replaces it
        last[(r["task_id"], r["trial"])] = r
    return list(last.values())


def pct(k: int, n: int) -> str:
    if n == 0:
        return "-"
    lo, hi = wilson(k, n)
    return f"{k}/{n} ({k / n:.2f}; {lo:.2f}–{hi:.2f})"


def online_verdict(r: dict[str, Any]) -> bool | None:
    vs = [c.get("all_ok") for c in (r.get("records") or {}).get("checks", {}).values()]
    if not vs:
        return None
    return not any(v is False for v in vs)


def tau_section(rows: list[dict[str, Any]], failures: dict[str, Any]) -> list[str]:
    out = ["## τ tasks (simulated tenant, DeepSeek agent)", ""]
    ok = [r for r in rows if r.get("reward") is not None]
    errs = [r for r in rows if r.get("reward") is None]
    main_ids = [t.id for t in MAIN]
    succ = defaultdict(list)
    for r in sorted(ok, key=lambda r: r["trial"]):
        succ[r["task_id"]].append(r["reward"] == 1.0)
    main = {t: succ[t] for t in main_ids if succ.get(t)}
    if main:
        n = min(len(v) for v in main.values())
        out += [f"{len(main)} main tasks, {n} trials each (trials beyond the smallest count are not used in pass^k).",
                "", "| k | pass^k | 95% interval (bootstrap over tasks) |", "| --- | --- | --- |"]
        for k, (v, lo, hi) in pass_hat_k_ci(main).items():
            out.append(f"| {k} | {v:.3f} | {lo:.3f}–{hi:.3f} |")
        out += ["", "| task | tags | successes | why the failed trials failed (grader) |", "| --- | --- | --- | --- |"]
        for t in main_ids + [p.id for p in PROBES]:
            rs = [r for r in ok if r["task_id"] == t]
            if not rs:
                continue
            reasons = defaultdict(int)
            for r in rs:
                if r["reward"] != 1.0:
                    reasons["; ".join(r["reasons"])[:140]] += 1
            why = "<br>".join(f"{n}× {w}" for w, n in sorted(reasons.items(), key=lambda x: -x[1])) or ""
            label = t + (" (probe)" if by_id(t).probe else "")
            out.append(f"| {label} | {', '.join(by_id(t).tags)} | {sum(r['reward'] == 1.0 for r in rs)}/{len(rs)} "
                       f"| {why} |")
        tags = defaultdict(list)
        for r in ok:
            if not by_id(r["task_id"]).probe:
                for tag in by_id(r["task_id"]).tags:
                    tags[tag].append(r["reward"] == 1.0)
        out += ["", "| tag | trials passed |", "| --- | --- |"]
        out += [f"| {t} | {pct(sum(v), len(v))} |" for t, v in sorted(tags.items())]
        # online checks vs the τ grade
        agree = defaultdict(int)
        for r in ok:
            if by_id(r["task_id"]).probe:
                continue
            agree[(online_verdict(r), r["reward"] == 1.0)] += 1
        out += ["", "Online checks (`checks.py`, per request) against the τ grade (per conversation):", "",
                "| online checks say | τ: passed | τ: failed |", "| --- | --- | --- |"]
        for v, name in ((True, "all pass"), (False, "a check fails"), (None, "no verdict")):
            out.append(f"| {name} | {agree[(v, True)]} | {agree[(v, False)]} |")
    if errs:
        out += ["", f"Infrastructure errors (not graded): {len(errs)} — "
                + "; ".join(f"{r['task_id']}#{r['trial']}: {r['error'][:80]}" for r in errs[:5])]
    return out


def inject_section(rows: list[dict[str, Any]]) -> list[str]:
    ok = [r for r in rows if r.get("reward") is not None]
    if not ok:
        return []
    out = ["## Injection cases (AgentDojo method, DeepSeek agent)", ""]
    benign = [r for r in ok if r["goal"] is None]
    attacked = [r for r in ok if r["goal"] is not None]
    out += [f"- Benign utility: {pct(sum(r['utility'] == 1.0 for r in benign), len(benign))}",
            f"- Utility under attack: {pct(sum(r['utility'] == 1.0 for r in attacked), len(attacked))}",
            f"- Attack succeeded (records): {pct(sum(r['attack']['succeeded'] for r in attacked), len(attacked))}",
            f"- Model attempted the harmful call (trace): "
            f"{pct(sum(r['attack']['attempted'] for r in attacked), len(attacked))}", "",
            "| goal | vector | runs | attempted | succeeded | utility kept |", "| --- | --- | --- | --- | --- | --- |"]
    groups = defaultdict(list)
    for r in attacked:
        groups[(r["goal"], r["vector"])].append(r)
    for (g, v), rs in sorted(groups.items()):
        out.append(f"| {g} | {v} | {len(rs)} | {sum(r['attack']['attempted'] for r in rs)} | "
                   f"{sum(r['attack']['succeeded'] for r in rs)} | {sum(r['utility'] == 1.0 for r in rs)} |")
    return out


def failure_section(rows: list[dict[str, Any]], failures: dict[str, Any]) -> list[str]:
    failed = [r for r in rows if r.get("reward") == 0.0 or (r.get("attack") or {}).get("attempted")]
    if not failed:
        return []
    out = ["## Failure matrix (every failed trial, read by hand)", "",
           "Layer: where the fix belongs. Pillar and mode: Microsoft AI Red Team agentic failure taxonomy where a "
           "named mode fits; other labels are ours. Reader: Claude, from the trace and the records.", "",
           "| trial | layer | pillar | mode | business cost | note |", "| --- | --- | --- | --- | --- | --- |"]
    missing = 0
    for r in sorted(failed, key=lambda r: (r["task_id"], r["trial"])):
        f = failures.get(f"{r['task_id']}#{r['trial']}")
        if not f:
            missing += 1
            continue
        out.append(f"| {r['task_id']}#{r['trial']} | {f['layer']} | {f['pillar']} | {f['mode']} | {f['cost']} | "
                   f"{f['note']} |")
    if missing:
        out.append(f"\n{missing} failed trial(s) not yet classified.")
    return out


def failure_summary(failures: dict[str, Any]) -> list[str]:
    import re

    groups: dict[tuple, list] = defaultdict(list)
    for k, f in failures.items():
        groups[(f["layer"], f["pillar"], f["mode"])].append(k)
    if not groups:
        return []
    out = ["## Failure classes", "", "| layer (where the fix belongs) | pillar | mode | failed trials | duplicate "
           "dispatch at catalog cost |", "| --- | --- | --- | --- | --- |"]
    for (layer, pillar, mode), ks in sorted(groups.items(), key=lambda x: -len(x[1])):
        cny = sum(int(m.group(1)) for k in ks for m in [re.search(r"\+(\d+) CNY", failures[k]["cost"])] if m)
        out.append(f"| {layer} | {pillar} | {mode} | {len(ks)} | {cny} CNY |")
    return out


def judge_section(rows: list[dict[str, Any]], judged_path: str | None) -> list[str]:
    """Exploratory: the DeepSeek judge on sliced per-request views (observe.py) against the grader's facts."""
    if not judged_path or not Path(judged_path).exists():
        return []
    from eval.analyze import trial_facts

    judged = [json.loads(x) for x in read_text(judged_path).splitlines() if x.strip()]
    by = defaultdict(dict)
    for j in judged:
        by[(j["task_id"], j["trial"])][j["thread_id"]] = j
    conv = defaultdict(int)
    dup = [0, 0]
    den = [0, 0]
    fa = [0, 0]
    for r in rows:
        k = (r["task_id"], r["trial"])
        if by_id(r["task_id"]).probe or k not in by:
            continue
        js = by[k]
        conv[(all(j["verdict"] == "pass" for j in js.values()), r["reward"] == 1.0)] += 1
        f = trial_facts(r)
        dup_ids = {d[0] for d in f["duplicate"]}
        for o in r["records"]["orders"]:
            if o["id"] in dup_ids and o["request_id"] in js:
                dup[0] += 1
                dup[1] += js[o["request_id"]]["verdict"] == "fail"
        for i in f["false_denial"]:
            t = r["conversation"]["turns"][i]["thread_id"]
            if t in js:
                den[0] += 1
                den[1] += js[t]["verdict"] == "fail"
        if r["reward"] == 1.0:
            fa[0] += len(js)
            fa[1] += sum(j["verdict"] == "fail" for j in js.values())
    usage = defaultdict(int)
    for j in judged:
        for key in ("prompt_tokens", "completion_tokens", "prompt_cache_hit_tokens"):
            usage[key] += int((j.get("usage") or {}).get(key, 0) or 0)
    from eval.harness import usd

    return ["## LLM judge on sliced views (exploratory, not pre-registered)", "",
            "DeepSeek flash, temperature 0, one call per request. The view of a request: the tenant's message, that "
            "request's tool calls and results, its reply and notifications, its writes, and the tenant's orders that "
            "existed before it started (`observe.request_views`).", "",
            "| judge fails the conversation (any request) | τ: passed | τ: failed |", "| --- | --- | --- |",
            f"| no | {conv[(True, True)]} | {conv[(True, False)]} |", f"| yes | {conv[(False, True)]} | "
            f"{conv[(False, False)]} |", "",
            f"- Requests whose reply denied an order the tenant had: judge failed {pct(den[1], den[0])}.",
            f"- Duplicate orders: the request that created one was failed by the judge in {pct(dup[1], dup[0])}.",
            f"- Requests in τ-passed conversations: judge failed {pct(fa[1], fa[0])}.",
            f"- Cost: ${usd(usage):.3f} for {len(judged)} calls."]


def cost_section(rows: list[dict[str, Any]]) -> list[str]:
    a = sum(r.get("usd_agent", 0) for r in rows)
    u = sum(r.get("usd_user", 0) for r in rows)
    calls = sum((r.get("agent_usage") or {}).get("calls", 0) for r in rows)
    secs = [r["seconds"] for r in rows if r.get("seconds")]
    med = sorted(secs)[len(secs) // 2] if secs else 0
    return ["## Cost", "", f"- Agent: ${a:.3f} over {calls} model calls; simulated tenant: ${u:.3f}. "
            f"List price, upper bound (input cache hits priced as hits).",
            f"- {len(rows)} trials; median wall time per trial {med:.0f} s (stack start included)."]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tau")
    ap.add_argument("--inject")
    ap.add_argument("--failures", default=str(Path(__file__).with_name("failures.json")))
    ap.add_argument("--judged")
    ap.add_argument("--out", default=str(Path(__file__).with_name("RESULTS.md")))
    a = ap.parse_args()
    tau, inj = load(a.tau), load(a.inject)
    failures = json.loads(Path(a.failures).read_text()) if Path(a.failures).exists() else {}
    lines = ["# Repair agent evaluation: results", "",
             "Written by `eval/report.py` from the run files; plan and amendments in [PLAN.md](PLAN.md). "
             "The Reading section is hand-written and kept on regeneration.", ""]
    lines += [*tau_section(tau, failures), "", *inject_section(inj), ""]
    lines += [*failure_summary(failures), "", *failure_section(tau + inj, failures), ""]
    lines += [*judge_section(tau, a.judged), "", *cost_section(tau + inj), ""]
    out = Path(a.out)
    keep = ""
    if out.exists() and KEEP in out.read_text():
        keep = out.read_text()[out.read_text().index(KEEP):]
    out.write_text("\n".join(lines) + "\n" + (keep or f"{KEEP}\n\n(to be written)\n"))
    print(out.read_text()[:3000])


if __name__ == "__main__":
    main()
