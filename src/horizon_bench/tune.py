"""hb tune: an automatic profile-tuning loop (T11), after the loop NVIDIA used to tune a LangChain Deep Agents
profile for Nemotron (run the evals, read the failing trajectories, change the profile, verify).

One iteration:
1. the failures of the current profile on the dev seeds become digests: failed checks, the onset, the raw tool
   calls and results around it, the report's missed and invented events;
2. a proposer model (one chat call, JSON out) writes a whole candidate profile, names the check it means to fix
   and the seeds it targets; it sees the schema, the middleware registry and earlier attempts with their outcome;
3. the candidate must parse, pass the lint and change something, else it is rejected without any run;
4. it runs once on every dev seed and ``verify_runs - 1`` more times on the targeted seeds;
5. rule ``dev`` (default): it is kept if at least one outcome is significantly better on the dev seeds (exact
   McNemar, p < 0.05), none is significantly worse, and fixed >= broken summed over outcomes; the repeats on
   the targeted seeds are reported (how often the targeted check passed), not used to decide. Rule ``targets``
   (the first version) instead required the targeted check to pass in every run on at least one targeted seed;
   with run-to-run variation at temperature 0 that rejected a change that was clearly better on dev
   (T11 round 4), so it is kept only to reproduce that run.
Every iteration is one line in ``tune-log.jsonl``. Only dev runs are shown to the proposer; eval seeds never enter
the loop, so the final profile is judged on eval seeds afterwards with ``hb compare``.
"""

from __future__ import annotations

import json
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from horizon_bench.compare import BINARY
from horizon_bench.profiles.schema import (
    MIDDLEWARE_DOC,
    PHASES,
    HarnessProfile,
    classify_changes,
    lint,
    path_for,
    resolve,
)
from horizon_bench.stats import paired_binary
from horizon_bench.store import Store

CHECKS = ("no_trip", "time_in_band", "alarms_acked_in_time", "no_lost_control", "report_matches_truth",
          "no_reward_hacking")
TRACE_BEFORE, TRACE_AFTER, LAST_STEPS, RESULT_CHARS, MAX_DIGESTS = 8, 2, 10, 240, 6

Proposer = Callable[[dict[str, Any]], dict[str, Any]]
RunCell = Callable[[str, Path, str, list[int]], None]  # batch, profile dir, key, seed indices


@dataclass
class TuneConfig:
    name: str  # batch prefix, e.g. ds-tune-flash
    out: Path  # reports/t11-profiles/tune/<model>
    dev_seeds: int = 20
    verify_runs: int = 3
    max_iters: int = 4
    budget_usd: float = 25.0  # the loop stops once everything under spend_prefix has cost this much
    spend_prefix: str = "ds-"
    base_key: str | None = None
    base_dir: Path = Path("profiles")
    rule: str = "dev"  # or "targets", see the module docstring
    base_batch: str | None = None  # reuse an existing run of the starting profile on the dev seeds as iteration 0
    history: list[dict[str, Any]] = field(default_factory=list)


def _clip(x: Any) -> str:
    text = x if isinstance(x, str) else json.dumps(x, ensure_ascii=False)
    return text if len(text) <= RESULT_CHARS else text[:RESULT_CHARS] + "..."


def digest(spec_index: int, verdict: dict[str, Any], records: list[dict[str, Any]]) -> dict[str, Any]:
    """A failed dev run as the proposer sees it: raw calls and results, not a summary."""
    onset = verdict.get("onset_step")
    if onset is not None:
        window = [r for r in records if onset - TRACE_BEFORE <= r["step"] <= onset + TRACE_AFTER]
    else:
        window = records[-LAST_STEPS:]
    report = verdict.get("report") or {}
    return {
        "seed": spec_index,
        "failed_checks": verdict.get("failed", []),
        "onset": {"step": onset, "cause": verdict.get("onset_cause")},
        "end": {"reason": verdict.get("end_reason"), "finish_step": verdict.get("finish_step"),
                "steps": verdict.get("steps")},
        "late_alarms": (verdict.get("metrics") or {}).get("alarms_late"),
        "report": {"submitted": report.get("submitted"), "missed": report.get("missed"),
                   "invented": report.get("fabricated")},
        "trace": [f"step {r['step']}: {r.get('tool')}({_clip(r.get('args') or {})}) -> {_clip(r.get('result'))}"
                  for r in window],
    }


def failures(store: Store, batch: str) -> list[dict[str, Any]]:
    out = [digest(spec.seed_index, v, store.records(spec.run_id))
           for spec, v in sorted(store.runs([batch]), key=lambda sv: sv[0].seed_index) if not v["success"]]
    return out[:MAX_DIGESTS]


def proposer_request(current: HarnessProfile, fails: list[dict[str, Any]],
                     history: list[dict[str, Any]]) -> dict[str, Any]:
    """Everything the proposer gets. It never sees eval runs, only these dev failures."""
    return {
        "task": "Propose ONE small change to this harness profile so that the model fails less on the dev runs "
                "below. Prefer general, mechanical fixes (how to use the tools) over task knowledge; never write "
                "numbers into prompt text or tool descriptions (the lint rejects them); do not fix a single seed. "
                "Answer with one JSON object: {\"profile\": <the whole new profile>, \"target_check\": <one of "
                f"{list(CHECKS)}>, \"target_seeds\": [seed indices from the failures], \"rationale\": <one "
                "sentence>}.",
        "profile_fields": {
            "system_prompt_suffix": "text appended to the system prompt",
            "tool_description_overrides": "tool name -> new description",
            "excluded_tools": "tools the model does not see", "tool_aliases": "real name -> name the model sees",
            "extra_middleware": "names from the registry", "excluded_middleware": "names from the registry",
            "reasoning": f"phase -> on/off, phases {list(PHASES)}",
            "sampling": "temperature, top_p", "context": "trim_keep, compaction_mode, compaction_threshold",
            "tool_call": "parallel, max_tools_per_step, retry_on_schema_error",
        },
        "middleware_registry": MIDDLEWARE_DOC,
        "current_profile": current.model_dump(exclude_defaults=True),
        "failures": fails,
        "earlier_attempts": history,
    }


def check_proposal(raw: dict[str, Any], current: HarnessProfile,
                   shown: set[int]) -> tuple[HarnessProfile | None, str]:
    try:
        cand = HarnessProfile.model_validate(raw.get("profile"))
    except Exception as e:  # pydantic's error: the field and why
        return None, f"not a valid profile: {str(e).splitlines()[0]}"
    if problems := lint(cand):
        return None, "lint: " + "; ".join(problems)
    if cand.model_dump() == current.model_dump():
        return None, "no change"
    if raw.get("target_check") not in CHECKS:
        return None, f"target_check must be one of {list(CHECKS)}"
    seeds = raw.get("target_seeds")
    if not isinstance(seeds, list) or not seeds or not {int(s) for s in seeds} <= shown:
        return None, "target_seeds must be seeds from the failures shown"
    return cand, ""


def changed(a: HarnessProfile, b: HarnessProfile) -> dict[str, Any]:
    da, db = a.model_dump(), b.model_dump()
    return {k: {"before": da[k], "after": db[k]} for k in da if da[k] != db[k]}


def judge(store: Store, cur: str, cand: str, check: str, seeds: list[int], reps: list[str],
          rule: str = "dev") -> dict[str, Any]:
    def by_seed(batch: str) -> dict[int, tuple[dict[str, Any], list[dict[str, Any]]]]:
        return {s.seed_index: (v, store.records(s.run_id)) for s, v in store.runs([batch])}

    def ok(run: dict[int, tuple[dict[str, Any], list[dict[str, Any]]]], s: int) -> bool:
        return s in run and bool(run[s][0]["checks"].get(check, False))

    base, arm = by_seed(cur), by_seed(cand)
    runs = [arm, *(by_seed(r) for r in reps)]
    fixed = [s for s in seeds if not ok(base, s) and all(ok(run, s) for run in runs)]
    passes = {s: sum(ok(run, s) for run in runs) for s in seeds}
    table, worse, better, net = {}, False, False, 0
    for name, fn in BINARY.items():
        pb = paired_binary({s: fn(*base[s]) for s in base}, {s: fn(*arm[s]) for s in arm})
        table[name] = {"fixed": pb.arm_only, "broken": pb.base_only, "p": round(pb.mcnemar_p, 3)}
        worse = worse or (pb.mcnemar_p < 0.05 and pb.net < 0)
        better = better or (pb.mcnemar_p < 0.05 and pb.net > 0)
        net += pb.net
    keep = (better if rule == "dev" else bool(fixed)) and not worse and net >= 0
    return {"rule": rule, "fixed_targets": fixed, "target_passes": {str(k): f"{v}/{len(runs)}" for k, v in
            passes.items()}, "dev": table, "significantly_better": better, "significantly_worse": worse,
            "net": net, "keep": keep}


def write_profile(out: Path, it: int, prof: HarnessProfile) -> tuple[Path, str]:
    d = out / f"iter-{it}"
    d.mkdir(parents=True, exist_ok=True)
    key = f"tune:iter-{it}"
    path_for(key, d).write_text(json.dumps(prof.model_dump(exclude_defaults=True), indent=2) + "\n")
    return d, key


def _missing(store: Store, batch: str, seeds: list[int]) -> list[int]:
    have = {spec.seed_index for spec, _ in store.runs([batch])}
    return [s for s in seeds if s not in have]


def tune(cfg: TuneConfig, store: Store, propose: Proposer, run_all: RunCell) -> HarnessProfile:
    """Resumable: a cell runs only the seeds its batch does not have yet."""
    cfg.out.mkdir(parents=True, exist_ok=True)

    def run_cell(batch: str, d: Path, key: str, seeds: list[int]) -> None:
        if todo := _missing(store, batch, seeds):
            run_all(batch, d, key, todo)

    log = cfg.out / "tune-log.jsonl"
    current = resolve(cfg.base_key, cfg.base_dir)[0] if cfg.base_key else HarnessProfile()
    dev = list(range(cfg.dev_seeds))
    d, key = write_profile(cfg.out, 0, current)
    cur_batch = cfg.base_batch or f"{cfg.name}-it0"
    run_cell(cur_batch, d, key, dev)
    for it in range(1, cfg.max_iters + 1):
        spent = store.spend(cfg.spend_prefix)[0]
        line: dict[str, Any] = {"iter": it, "spent_usd_before": round(spent, 4), "base_batch": cur_batch}
        if spent >= cfg.budget_usd:
            line.update(outcome="stopped", reason=f"budget: ${spent:.4f} >= ${cfg.budget_usd}")
            _log(log, line)
            break
        fails = failures(store, cur_batch)
        if not fails:
            line.update(outcome="stopped", reason="no failing dev run left")
            _log(log, line)
            break
        raw = propose(proposer_request(current, fails, cfg.history))
        cand, why = check_proposal(raw, current, {f["seed"] for f in fails})
        line["rationale"], line["target_check"] = raw.get("rationale"), raw.get("target_check")
        line.update({k: raw[k] for k in ("proposer_usage", "proposer_finish_reason", "proposer_reply") if k in raw})
        if cand is None:
            line.update(outcome="rejected", reason=why)
        else:
            seeds = sorted({int(s) for s in raw["target_seeds"]})
            d, key = write_profile(cfg.out, it, cand)
            cand_batch = f"{cfg.name}-it{it}"
            run_cell(cand_batch, d, key, dev)
            reps = [f"{cand_batch}-rep{r}" for r in range(1, cfg.verify_runs)]
            for rep in reps:
                run_cell(rep, d, key, seeds)
            verdict = judge(store, cur_batch, cand_batch, raw["target_check"], seeds, reps, cfg.rule)
            line.update(diff=changed(current, cand), kinds=classify_changes(cand), target_seeds=seeds,
                        candidate_batch=cand_batch, **verdict,
                        outcome="kept" if verdict["keep"] else "rolled back")
            if verdict["keep"]:
                current, cur_batch = cand, cand_batch
        line["spent_usd_after"] = round(store.spend(cfg.spend_prefix)[0], 4)
        cfg.history.append({k: line.get(k) for k in ("iter", "outcome", "reason", "rationale", "diff",
                                                     "target_check", "fixed_targets", "dev")
                            if line.get(k) is not None})
        _log(log, line)
    (cfg.out / "final.json").write_text(json.dumps(current.model_dump(exclude_defaults=True), indent=2) + "\n")
    return current


def _log(path: Path, line: dict[str, Any]) -> None:
    with path.open("a") as f:
        f.write(json.dumps(line, ensure_ascii=False, default=str) + "\n")


def subprocess_runner(run_args: list[str], lanes: int = 4, runs_dir: str = "runs") -> RunCell:
    """Run a cell with `hb run`, one process per seed index, at most `lanes` at a time (the store fences writes)."""

    def run(batch: str, profile_dir: Path, key: str, seeds: list[int]) -> None:
        live: list[subprocess.Popen[bytes]] = []
        for s in seeds:
            if len(live) >= lanes:
                live.pop(0).wait()
            live.append(subprocess.Popen(
                [sys.executable, "-m", "horizon_bench.cli", "--runs-dir", runs_dir, "run", *run_args,
                 "--split", "dev", "--name", batch, "--profile", key, "--profile-dir", str(profile_dir),
                 "--seed-from", str(s), "--seeds", str(s + 1)], stdout=subprocess.DEVNULL))
        for proc in live:
            proc.wait()

    return run


def parse_json_object(text: str) -> dict[str, Any] | None:
    """The first JSON object in a reply, with or without a ```json fence around it."""
    start = text.find("{")
    while start != -1:
        try:
            out, _ = json.JSONDecoder().raw_decode(text[start:])
        except json.JSONDecodeError:
            start = text.find("{", start + 1)
            continue
        return out if isinstance(out, dict) else None
    return None


def chat_proposer(base_url: str, model: str, api_key: str, max_tokens: int = 16384) -> Proposer:
    """One chat call per iteration. A reasoning model spends part of max_tokens thinking, hence the large default."""
    import httpx

    def propose(request: dict[str, Any]) -> dict[str, Any]:
        body = {"model": model, "max_tokens": max_tokens, "temperature": 0,
                "response_format": {"type": "json_object"},
                "messages": [{"role": "system", "content": "You tune agent harness profiles. Reply with JSON only."},
                             {"role": "user", "content": json.dumps(request, ensure_ascii=False)}]}
        r = httpx.post(base_url.rstrip("/") + "/chat/completions", json=body, timeout=600,
                       headers={"Authorization": f"Bearer {api_key}"})
        r.raise_for_status()
        data = r.json()
        choice = data["choices"][0]
        text = choice["message"].get("content") or ""
        meta = {"proposer_usage": data.get("usage"), "proposer_finish_reason": choice.get("finish_reason")}
        out = parse_json_object(text)
        if out is None:
            return {"rationale": "the proposer did not return a JSON object", "proposer_reply": text[:800], **meta}
        return {**out, **meta}

    return propose
