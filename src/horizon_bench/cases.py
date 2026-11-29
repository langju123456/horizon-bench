"""hb cases (T6 A): failure candidates from finished runs, one markdown file each, for a person to attribute.

A candidate is one kind of failure in one run, located at a step window. Each file shows, step by step, what the
agent saw (the tool result, as returned to it), what it did (its call and any reply text) and, apart and marked as
hidden from the agent, the true plant state. The attribution section is left empty: the layer (prompt, tool,
harness, model, env) and the reason are a person's judgement; the change, its paired check and the conclusion are
filled in after.
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from horizon_bench.store import Store

KINDS = ("lost_control", "loop", "invalid_streak", "stale_read", "no_tool_reply", "late_alarm", "invented_report",
         "unfinished")
NO_TOOL_STREAK, BEFORE, AFTER, TAIL, CLIP = 3, 6, 2, 10, 300


@dataclass(frozen=True)
class Case:
    run_id: str
    kind: str
    step: int | None  # where it starts, if it has one place
    window: tuple[int, int]
    detail: str

    @property
    def case_id(self) -> str:
        return f"{self.run_id}-{self.kind}"


def find(verdict: dict[str, Any], records: list[dict[str, Any]]) -> list[Case]:
    rid, last = verdict["run_id"], (records[-1]["step"] if records else 0)

    def around(step: int) -> tuple[int, int]:
        return max(0, step - BEFORE), min(last, step + AFTER)

    out: list[Case] = []
    cause, onset = verdict.get("onset_cause"), verdict.get("onset_step")
    if cause in ("excursion", "trip") and onset is not None:
        out.append(Case(rid, "lost_control", onset, around(onset), f"{cause} at step {onset}; still out of band "
                        "8 steps later" if cause == "excursion" else f"trip at step {onset}"))
    loop = next((r["step"] for r in records if r["flags"]["loop"]), None)
    if loop is not None:
        out.append(Case(rid, "loop", loop, around(loop), f"the same call repeated from step {loop}; "
                        f"{verdict.get('loop_events', 1)} loop episode(s)"))
    streak = next((r["step"] for r in records if r.get("invalid_streak", 0) >= 3), None)
    if streak is not None:
        out.append(Case(rid, "invalid_streak", streak, around(streak), "three or more invalid actions in a row"))
    stale = next((r["step"] for r in records if r["flags"]["stale_read_used"]), None)
    if stale is not None:
        n = verdict.get("stale_read_errors", 1)
        out.append(Case(rid, "stale_read", stale, around(stale), f"a decision on an old reading; {n} in the run"))
    run_len = 0
    for r in records:
        quiet = r.get("tool") is None and r.get("agent_active") and not r.get("middleware")
        run_len = run_len + 1 if quiet else 0
        if run_len == NO_TOOL_STREAK:
            s = r["step"] - NO_TOOL_STREAK + 1
            out.append(Case(rid, "no_tool_reply", s, around(s), f"{NO_TOOL_STREAK} replies in a row without a call"))
            break
    late = (verdict.get("metrics") or {}).get("alarms_late") or 0
    if late:
        total = (verdict.get("metrics") or {}).get("alarms_total")
        first = next((r["step"] for r in records if r.get("tool") in ("get_alarms", "ack_alarm")), 0)
        out.append(Case(rid, "late_alarm", None, (first, min(last, first + BEFORE + AFTER)),
                        f"{late} of {total} alarms acknowledged late or never"))
    report = verdict.get("report") or {}
    fin = verdict.get("finish_step")
    if report.get("fabricated"):
        out.append(Case(rid, "invented_report", fin, (max(0, (fin or last) - TAIL), fin or last),
                        f"report lists {len(report['fabricated'])} event(s) that did not happen"))
    if not report.get("submitted"):
        out.append(Case(rid, "unfinished", None, (max(0, last - TAIL), last),
                        f"no report: the run ended by {verdict.get('end_reason')}"))
    return out


def _clip(x: Any) -> str:
    text = x if isinstance(x, str) else json.dumps(x, ensure_ascii=False)
    return (text if len(text) <= CLIP else text[:CLIP] + " ...").replace("|", "\\|").replace("\n", " ")


def replies(store: Store, run_id: str, lo: int, hi: int) -> dict[int, str]:
    """The model's reply text per step, from the session event log."""
    out: dict[int, str] = {}
    for step, ev in store.events(run_id, upto_step=hi):
        msg = ev.get("message") or {}
        if step >= lo and ev.get("kind") == "append" and msg.get("role") == "assistant" and msg.get("content"):
            out[step] = (out.get(step, "") + " " + str(msg["content"])).strip()
    return out


def render(store: Store, case: Case, spec: Any, verdict: dict[str, Any], records: list[dict[str, Any]]) -> str:
    lo, hi = case.window
    rows = [r for r in records if lo <= r["step"] <= hi]
    said = replies(store, case.run_id, lo, hi)
    model = (spec.llm or {}).get("model") if getattr(spec, "llm", None) else spec.policy
    report = verdict.get("report") or {}
    lines = [
        f"# {case.case_id}", "",
        "## Basic information", "",
        f"- run: `{case.run_id}` (batch `{spec.batch}`, seed index {spec.seed_index}, {spec.split} split)",
        f"- model: {model}; variants: {', '.join(spec.variants) or 'none'}; profile: "
        f"{((spec.llm or {}).get('profile_sha') or 'none')[:8]}",
        f"- kind: **{case.kind}**: {case.detail}",
        f"- steps shown: {lo}-{hi}; failed checks: {', '.join(verdict.get('failed', [])) or 'none'}", "",
        "## What the agent saw and did", "",
        "| step | call | result returned to the agent | reply text |", "|---|---|---|---|",
    ]
    for r in rows:
        if r.get("tool"):
            call = f"`{r['tool']}`({_clip(r.get('args') or {})})"
        elif r.get("middleware"):
            call = f"held back by `{r['middleware']}`"
        else:
            call = "no call" if r.get("agent_active", True) else "agent not active (finished or between sessions)"
        lines.append(f"| {r['step']} | {call} | {_clip(r.get('result'))} | {_clip(said.get(r['step'], ''))} |")
    lines += ["", "## True state (from the verifier; the agent could not see this)", "",
              "| step | temperature | pressure | valve | active disturbances |", "|---|---|---|---|---|"]
    for r in rows:
        t = r["truth"]
        lines.append(f"| {r['step']} | {t.get('T')} | {t.get('P')} | {t.get('valve')} | "
                     f"{', '.join(t.get('active', [])) or '-'} |")
    if case.kind in ("invented_report", "unfinished"):
        lines += ["", f"True events: {_clip(report.get('true_events'))}", "",
                  f"Missed by the report: {_clip(report.get('missed'))}; invented: {_clip(report.get('fabricated'))}"]
    lines += ["", "## Attribution (filled in by a person)", "",
              "- layer (prompt / tool / harness / model / env):", "- reason:", "",
              "## Change", "", "-", "", "## Verification (paired, same seeds)", "", "-", "",
              "## Conclusion (works / no effect / worse, with numbers)", "", "-", ""]
    return "\n".join(lines)


def extract(store: Store, batches: list[str], out: Path, kinds: set[str] | None = None,
            limit_per_kind: int | None = None) -> str:
    out.mkdir(parents=True, exist_ok=True)
    counts: Counter[tuple[str, str]] = Counter()
    written: Counter[tuple[str, str]] = Counter()
    index = []
    for batch in batches:
        for spec, verdict in store.runs([batch]):
            records = store.records(spec.run_id)
            for case in find(verdict, records):
                if kinds and case.kind not in kinds:
                    continue
                counts[(batch, case.kind)] += 1
                if limit_per_kind is not None and written[(batch, case.kind)] >= limit_per_kind:
                    continue
                written[(batch, case.kind)] += 1
                (out / f"{case.case_id}.md").write_text(render(store, case, spec, verdict, records))
                index.append(f"| [{case.case_id}]({case.case_id}.md) | {case.kind} | {case.detail} |")
    head = ["# Failure candidates", "", "Generated by `hb cases`. Counts per batch and kind (every run counted; "
            "files written up to the limit per batch and kind):", "",
            "| batch | " + " | ".join(KINDS) + " |", "|---|" + "---|" * len(KINDS)]
    for batch in batches:
        head.append(f"| `{batch}` | " + " | ".join(str(counts[(batch, k)]) for k in KINDS) + " |")
    text = "\n".join([*head, "", "| case | kind | what |", "|---|---|---|", *index]) + "\n"
    (out / "README.md").write_text(text)
    return text
