"""Check the bad-case library (badcases/<family>/<id>.json) and print it as a table.

    python scripts/badcases_check.py            # validate; exit 1 on any problem
    python scripts/badcases_check.py --table    # also print a markdown table of the entries

Each entry is one failure class. The fields follow published practice:
- the failure taxonomy of error analysis (Husain and Shankar);
- the who / when / why of each example (Who&When, ICML 2025);
- the MAST and TRAIL category names where the agent is at fault (`maps_to`).

The checks:
1. Required fields are present and enums are valid.
2. The id and folder match the file.
3. A fixed or still-reproducing entry names a regression test, and every named test exists in the suite (collected
   with `pytest --collect-only`).
4. Every listed commit exists, checked when git history is available.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT / "badcases"
FAMILIES = {"reactor", "rental", "quant", "code_actions"}
# the attribution layers of the JD ("数据 / rubric / verifier / 环境实现 / 真实轨迹"), plus harness and infrastructure
LAYERS = {"data", "rubric", "verifier", "env_impl", "trajectory", "harness", "infra"}
STATUSES = {"open", "fixed", "reproducing"}  # reproducing: a fix exists and the failure still shows up
REQUIRED = ("id", "family", "title", "definition", "layer", "maps_to", "examples", "evidence", "root_cause", "fix",
            "regression_test", "status", "sources")
EXAMPLE_FIELDS = ("batch", "seed_index", "ticket", "step", "who", "when", "why")


def load() -> list[tuple[Path, dict[str, Any]]]:
    return [(p, json.loads(p.read_text())) for p in sorted(LIBRARY.glob("*/*.json"))]


def tests_of(entry: dict[str, Any]) -> list[str]:
    t = entry.get("regression_test")
    return [] if t is None else [t] if isinstance(t, str) else list(t)


def collected_tests() -> set[str]:
    out = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-o", "addopts=", "tests"],
                         cwd=ROOT, capture_output=True, text=True, check=False).stdout
    return {line.split("[", 1)[0] for line in out.splitlines() if "::" in line}


def commit_exists(sha: str) -> bool | None:
    try:
        r = subprocess.run(["git", "cat-file", "-e", f"{sha}^{{commit}}"], cwd=ROOT, capture_output=True, check=False)
    except FileNotFoundError:
        return None
    return r.returncode == 0


def problems(entries: list[tuple[Path, dict[str, Any]]], tests: set[str] | None = None,
             check_commits: bool = True) -> list[str]:
    tests = collected_tests() if tests is None else tests
    has_history = check_commits and commit_exists("HEAD") is True
    out: list[str] = []
    ids: set[str] = set()
    for path, e in entries:
        where = str(path.relative_to(ROOT))
        out += [f"{where}: missing {k}" for k in REQUIRED if k not in e]
        if e.get("id") != path.stem:
            out.append(f"{where}: id {e.get('id')!r} does not match the file name")
        eid = str(e.get("id"))
        if eid in ids:
            out.append(f"{where}: duplicate id {eid!r}")
        ids.add(eid)
        if e.get("family") not in FAMILIES or e.get("family") != path.parent.name:
            out.append(f"{where}: family {e.get('family')!r} not in {sorted(FAMILIES)} or not its folder")
        if e.get("layer") not in LAYERS:
            out.append(f"{where}: layer {e.get('layer')!r} not in {sorted(LAYERS)}")
        if e.get("status") not in STATUSES:
            out.append(f"{where}: status {e.get('status')!r} not in {sorted(STATUSES)}")
        maps = e.get("maps_to")
        if not isinstance(maps, dict) or not {"mast", "trail"} <= set(maps):
            out.append(f"{where}: maps_to needs mast and trail (null where they do not apply)")
        if not e.get("examples"):
            out.append(f"{where}: no example")
        for i, ex in enumerate(e.get("examples") or []):
            out += [f"{where}: example {i} missing {k}" for k in EXAMPLE_FIELDS if k not in ex]
        fix = e.get("fix") or {}
        if fix.get("layer") not in LAYERS:
            out.append(f"{where}: fix.layer {fix.get('layer')!r} not in {sorted(LAYERS)}")
        if e.get("status") in ("fixed", "reproducing") and not (tests_of(e) and fix.get("commits")):
            out.append(f"{where}: a {e.get('status')} entry needs a regression test and the fix commits")
        out += [f"{where}: regression test {t} is not in the suite" for t in tests_of(e) if t not in tests]
        if has_history:
            out += [f"{where}: commit {c} not found" for c in fix.get("commits", []) if commit_exists(c) is False]
    return out


def table(entries: list[tuple[Path, dict[str, Any]]]) -> str:
    rows = ["| family | id | layer | status | regression test |", "| --- | --- | --- | --- | --- |"]
    for _, e in sorted(entries, key=lambda pe: (pe[1]["family"], pe[1]["status"], pe[1]["id"])):
        test = ", ".join(t.split("::")[-1] for t in tests_of(e)) or "-"
        rows.append(f"| {e['family']} | {e['id']} | {e['layer']} | {e['status']} | {test} |")
    return "\n".join(rows)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--table", action="store_true")
    args = ap.parse_args()
    entries = load()
    found = problems(entries)
    if args.table:
        print(table(entries))
    for p in found:
        print("PROBLEM", p)
    print(f"{len(entries)} entries, {len(found)} problems")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
