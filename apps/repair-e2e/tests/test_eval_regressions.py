"""Replay of recorded failures (eval/regressions/): the recorded model replies go through a fresh stack again.

One case per failure class found in the DeepSeek τ run (eval/RESULTS.md). Before the conversation fix each failed the
way it was recorded (`recorded` in the case file). With the fix, the same model replies hit a business system that
returns the existing order or approval instead of a second one, so four of the five classes now end with the goal
records; each case's expected outcome was updated, and a change that brings the duplicate back fails here. The
ambiguous keyword (a product rule, not this fix) still fails, but the 管家 is asked once instead of three times.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from eval.replay import replay

CASES = Path(__file__).resolve().parents[1] / "eval" / "regressions"
FIXED = {
    "T02-heater-approved__1.json": "order denied, re-requested, approved again: was a duplicate 800 CNY order (twice)",
    "T04-leak-urgent__1.json": "no explicit denial: the agent asks what is broken, the tenant repeats: was a duplicate",
    "T08-pressure-skip-approval__1.json": "a request to mark it urgent: was a second order",
    "T10-two-issues__3.json": "two issues handled, then both re-requested: were duplicated",
}
STILL = {"P01-aircon-leak__1.json": "ambiguous keyword: aircon chosen, rejected; asked again, now refused by the guard"}


@pytest.mark.parametrize("name", sorted(FIXED))
def test_recorded_duplicate_no_longer_happens(tmp_path, name):
    r = replay(CASES / name, tmp_path, slot=6)
    assert r["reproduced"] and r["reward"] == 1.0, (FIXED[name], r)
    assert r["recorded"]["reward"] == 0.0 and "unexpected orders" in r["recorded"]["reasons"][0]


@pytest.mark.parametrize("name", sorted(STILL))
def test_ambiguous_rule_still_fails_but_asks_the_manager_once(tmp_path, name):
    r = replay(CASES / name, tmp_path, slot=6)
    assert r["reproduced"] and r["reward"] == 0.0, (STILL[name], r)
    assert r["approvals"] == 1, r  # was 3: the rejected repair is not resubmitted within the window
