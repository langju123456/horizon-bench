"""The bad-case library (badcases/): every entry is well formed and closes with a regression test that exists.

The two tests after the library check are regression tests owned by library entries that had none elsewhere.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

from conftest import make_spec
from horizon_bench.env.quant_factor import system_prompt
from horizon_bench.env.rental_tools import RentalToolBox
from horizon_bench.env.rental_world import RentalWorld

ROOT = Path(__file__).resolve().parents[1]


def _checker() -> Any:
    spec = importlib.util.spec_from_file_location("badcases_check", ROOT / "scripts" / "badcases_check.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_library_is_valid_and_every_named_test_exists() -> None:
    check = _checker()
    entries = check.load()
    assert entries
    assert check.problems(entries) == []


def test_every_fixed_entry_names_its_fix_and_test() -> None:
    check = _checker()
    for _, e in check.load():
        if e["status"] != "open":
            assert check.tests_of(e) and e["fix"]["commits"], e["id"]


# ---- differential-measurement-error ---------------------------------------------------------------------------
def _move_out(variants: tuple[str, ...]) -> tuple[RentalToolBox, dict[str, Any], str]:
    for seed in range(200):
        world = RentalWorld(seed, 60)
        for t in world.s.tickets:
            if t["kind"] != "move_out":
                continue
            contract = world.contracts[t["expect"]["contract"]]
            insp = next(i for i in world.inspections.values() if i["contract_id"] == contract["id"])
            if len(insp["items"]) < 2:
                continue
            world.s.step = t["arrive_step"]
            a, b = (float(i["amount"]) for i in insp["items"][:2])
            text = f"扣 {a:g} 元、{b:g} 元，合计 {a + b:g} 元。"
            tb = RentalToolBox(world, "rich", variants)
            tb.execute("reply", {"ticket_id": t["id"], "text": text, "cites": [insp["id"], contract["id"]],
                                 "outcome": "resolved"})
            return tb, t, text
    raise AssertionError("no move-out ticket with two damage items")


def test_one_wrong_rule_penalised_base_and_only_rewrote_code_under_v1() -> None:
    base, _, text = _move_out(())
    assert [v["rule"] for v in base.w.s.violations] == ["facts_from_records"]  # sent, then charged
    assert any(r["text"] == text for r in base.w.s.replies)
    code, _, _ = _move_out(("rules_code",))
    assert not code.w.s.violations and not code.w.s.replies  # refused before it ran: no charge, a rewrite instead
    assert [d["rule"] for d in code.w.s.denials] == ["facts_from_records"]
    for variants in (("rental_v2",), ("rules_code", "rental_v2")):
        fixed, _, _ = _move_out(variants)
        assert not fixed.w.s.violations and not fixed.w.s.denials and fixed.w.s.replies


# ---- factor-direction-unspecified -----------------------------------------------------------------------------
def test_the_quant_task_says_which_way_a_factor_points() -> None:
    prompt = system_prompt(make_spec("oracle", horizon=40, family="quant_factor"))
    assert "A higher factor value must mean a higher expected" in prompt
    assert "rank IC" in prompt
