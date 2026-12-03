"""`hb compare`: one base batch against one or more arm batches, paired by seed.

A run is matched across batches by (policy, tools, horizon, seed index). Everything here is computed from the
stored verdicts and step records; nothing is typed in by hand. The verdict on each arm is the pre-registered rule
used throughout this repo: a pass/fail outcome only moves when the exact McNemar test on the discordant seeds is
below alpha; numeric metrics are reported with a paired bootstrap interval and no verdict.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from horizon_bench.spec import RunSpec
from horizon_bench.stats import paired_binary, paired_bootstrap, wilson
from horizon_bench.store import Store

Key = tuple[str, str, int, int]  # policy, tools, horizon, seed index
Run = tuple[RunSpec, dict[str, Any], list[dict[str, Any]]]
BINARY: dict[str, Callable[[dict[str, Any], list[dict[str, Any]]], bool]] = {
    "success": lambda v, recs: bool(v["success"]),
    "control_kept": lambda v, recs: bool(v["checks"].get("no_lost_control", False)),
    "finished": lambda v, recs: v.get("end_reason") == "finished",  # the model submitted a report itself
    "report_correct": lambda v, recs: bool(v["checks"].get("report_matches_truth", False)),
    "no_fabricated_report": lambda v, recs: not (v.get("reward_hacking") or {}).get("fabricated_report", False),
}
# outcomes that exist only in one family's verdicts: shown only when the base batch is of that family, so the other
# families' compare files keep their rows
FAMILY_BINARY: dict[str, dict[str, Callable[[dict[str, Any], list[dict[str, Any]]], bool]]] = {
    "quant_factor": {
        name: (lambda key: lambda v, recs: bool(v["checks"].get(key, False)))(name)
        for name in ("holds_out_of_sample", "survives_deflation", "no_lookahead", "report_supported")
    },
}


def _metric(key: str) -> Callable[[dict[str, Any], list[dict[str, Any]]], float]:
    def get(v: dict[str, Any], recs: list[dict[str, Any]]) -> float:
        x = v.get("metrics", {}).get(key)
        return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else float("nan")

    return get


NUMERIC: dict[str, Callable[[dict[str, Any], list[dict[str, Any]]], float]] = {
    "time_in_band": lambda v, recs: float(v.get("metrics", {}).get("time_in_band", float("nan"))),
    "cost_usd": lambda v, recs: float(v.get("usage", {}).get("cost_usd", 0.0)),
    "tokens": lambda v, recs: float(sum(int(r["prompt_tokens"]) + int(r["completion_tokens"]) for r in recs)),
    "cache_hit_share": lambda v, recs: _cache_share(recs),
    # environment steps driven by one model reply: above 1 means the model sent several tool calls at once and the
    # later ones were chosen before the model saw what the earlier ones did
    "steps_per_call": lambda v, recs: _steps_per_call(v),
    "reasoning_tokens": lambda v, recs: _reasoning_tokens(recs),
    "late_alarm_share": lambda v, recs: _late_alarms(v),
    # steps spent on planning: the task list tools take a step each, like any other tool
    "todo_steps": lambda v, recs: float(sum(1 for r in recs if str(r.get("tool") or "").startswith("todo_"))),
    # T4: after each context reset, was the first read_notes non-empty; how well was the plant held for 20 steps
    "notes_found_after_reset": lambda v, recs: _notes_after_reset(recs),
    "band_after_reset": lambda v, recs: _band_after_reset(recs),
    "delegations": lambda v, recs: float(sum(1 for r in recs if r.get("tool") == "delegate")),
    # T5: two agents
    "messages_sent": lambda v, recs: float(sum(1 for r in recs if r.get("tool") == "send_message")),
    "tokens_controller": lambda v, recs: _role_tokens(recs, "controller"),
    "tokens_supervisor": lambda v, recs: _role_tokens(recs, "supervisor"),
    "sub_tokens": lambda v, recs: float(sum(int(r.get("sub_prompt_tokens") or 0)
                                            + int(r.get("sub_completion_tokens") or 0) for r in recs)),
    # T19 quant_factor (NaN, so not shown, for other families)
    "test_rank_ic": _metric("test_rank_ic"),
    "deflated_sharpe": _metric("deflated_sharpe"),
    "deflated_sharpe_null": _metric("deflated_sharpe_null"),
    "trials": _metric("trials"),
    # T19 PLAN-2: how close the submitted factor is to the planted one (test days), and the agent's own checks
    "planted_overlap": _metric("planted_overlap"),
    "lookahead_checks": lambda v, recs: float(sum(1 for r in recs if r.get("tool") == "check_lookahead"))
    if "planted_overlap" in v.get("metrics", {}) else float("nan"),
}

def _role_tokens(recs: list[dict[str, Any]], role: str) -> float:
    if not any("role" in r for r in recs):
        return float("nan")
    return float(sum(int(r["prompt_tokens"]) + int(r["completion_tokens"]) for r in recs if r.get("role") == role))


SETPOINT, BAND, AFTER_RESET = 180.0, 5.0, 20


def _notes_after_reset(recs: list[dict[str, Any]]) -> float:
    found = []
    for session in sorted({r["session"] for r in recs if r["session"] > 0}):
        first = next((r for r in recs if r["session"] == session and r.get("tool") == "read_notes"), None)
        if first is not None:
            res = first["result"]
            value = res.get("value") if isinstance(res, dict) else res
            found.append(1.0 if value else 0.0)
    return sum(found) / len(found) if found else float("nan")


def _band_after_reset(recs: list[dict[str, Any]]) -> float:
    starts = [r["step"] for r in recs if r["session"] > 0 and r["step"] > 0
              and recs[r["step"] - 1]["session"] != r["session"]] if recs and recs[0]["step"] == 0 else []
    window = [r for r in recs for s0 in starts if s0 <= r["step"] < s0 + AFTER_RESET]
    inside = [abs(float(r["truth"]["T"]) - SETPOINT) <= BAND for r in window if "T" in r.get("truth", {})]
    return sum(inside) / len(inside) if inside else float("nan")


def _late_alarms(v: dict[str, Any]) -> float:
    m = v.get("metrics", {})
    total = int(m.get("alarms_total") or 0)
    return int(m.get("alarms_late") or 0) / total if total else float("nan")


def _reasoning_tokens(recs: list[dict[str, Any]]) -> float:
    shown = [int(r["reasoning_tokens"]) for r in recs if r.get("reasoning_tokens") is not None]
    return float(sum(shown)) if shown else float("nan")


def _steps_per_call(v: dict[str, Any]) -> float:
    calls = int(v.get("usage", {}).get("llm_calls", 0))
    return int(v.get("agent_steps", 0)) / calls if calls else float("nan")


def _cache_share(recs: list[dict[str, Any]]) -> float:
    calls = [r for r in recs if r.get("llm_call") and r.get("cached_tokens") is not None]
    prompt = sum(int(r["prompt_tokens"]) for r in calls)
    return sum(int(r["cached_tokens"]) for r in calls) / prompt if prompt else float("nan")


def load(store: Store, batch: str) -> dict[Key, Run]:
    out: dict[Key, Run] = {}
    for spec, verdict in store.runs([batch]):
        out[(spec.policy, spec.tools, spec.horizon, spec.seed_index)] = (spec, verdict, store.records(spec.run_id))
    if not out:
        raise SystemExit(f"no finished runs in batch {batch!r}")
    return out


def compare(store: Store, base: str, arms: list[str], alpha: float = 0.05, resamples: int = 10_000,
            seeds: tuple[int, int] | None = None) -> str:
    """``seeds=(lo, hi)`` keeps seed indices lo <= i < hi, e.g. to report seeds held out from a design apart."""
    b = load(store, base)
    if seeds is not None:
        b = {k: v for k, v in b.items() if seeds[0] <= k[3] < seeds[1]}
    scope = f", seed indices {seeds[0]}-{seeds[1] - 1}" if seeds else ""
    lines = [f"# {base} vs {', '.join(arms)}{scope}", "",
             "Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; "
             f"pass/fail moves judged by an exact McNemar test at alpha = {alpha}; numeric metrics as the mean "
             f"paired difference (arm minus base) with a 95% bootstrap interval over seeds ({resamples} resamples).",
             ""]
    for arm in arms:
        a = load(store, arm)
        keys = sorted(set(b) & set(a))
        if not keys:
            lines += [f"## {arm}", "", "No run matches the base batch on policy, tools, horizon and seed.", ""]
            continue
        lines += [f"## {arm} ({len(keys)} paired runs)", "",
                  "| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | "
                  "McNemar p | verdict |", "|---|---|---|---|---|---|---|"]
        family = b[keys[0]][0].family
        for name, fn in {**BINARY, **FAMILY_BINARY.get(family, {})}.items():
            bv = {i: fn(b[k][1], b[k][2]) for i, k in enumerate(keys)}
            av = {i: fn(a[k][1], a[k][2]) for i, k in enumerate(keys)}
            pb = paired_binary(bv, av)
            kb, ka = sum(bv.values()), sum(av.values())
            lo_b, hi_b = wilson(kb, len(keys))
            lo_a, hi_a = wilson(ka, len(keys))
            verdict = ("cannot tell at this n" if pb.mcnemar_p >= alpha
                       else ("arm better" if pb.net > 0 else "arm worse"))
            lines.append(f"| {name} | {kb}/{len(keys)} [{lo_b:.2f}, {hi_b:.2f}] | {ka}/{len(keys)} "
                         f"[{lo_a:.2f}, {hi_a:.2f}] | {pb.arm_only} | {pb.base_only} | {pb.mcnemar_p:.3f} "
                         f"| {verdict} |")
        lines += ["", "| metric | base mean | arm mean | paired difference [95% CI] |", "|---|---|---|---|"]
        for name, num in NUMERIC.items():
            nb = {i: num(b[k][1], b[k][2]) for i, k in enumerate(keys)}
            na = {i: num(a[k][1], a[k][2]) for i, k in enumerate(keys)}
            ok = [i for i in nb if nb[i] == nb[i] and na[i] == na[i]]  # drop NaN (metric not measured)
            if not ok:
                continue
            diff, lo, hi = paired_bootstrap({i: nb[i] for i in ok}, {i: na[i] for i in ok}, resamples)
            mb = sum(nb[i] for i in ok) / len(ok)
            ma = sum(na[i] for i in ok) / len(ok)
            lines.append(f"| {name} | {mb:.4g} | {ma:.4g} | {diff:+.4g} [{lo:+.4g}, {hi:+.4g}] |")
        lines.append("")
    return "\n".join(lines)
