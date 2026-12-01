"""Replay of recorded failures (eval/regressions/): the recorded model replies go through a fresh stack again.

One case per failure class found in the DeepSeek τ run (eval/RESULTS.md). Each must still fail the same way. When a
change to the agent service or the business system fixes a class, its case stops reproducing: that is the change
working, and the case is updated with the new expected outcome. `python -m eval.replay --all` replays every case.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from eval.replay import replay

CASES = Path(__file__).resolve().parents[1] / "eval" / "regressions"
CLASSES = {
    "T02-heater-approved__1.json": "order denied, re-requested, approved again, duplicate 800 CNY order (twice)",
    "T04-leak-urgent__1.json": "no explicit denial: the agent asks what is broken, the tenant repeats, duplicate",
    "T08-pressure-skip-approval__1.json": "a request to mark it urgent creates a second order",
    "T10-two-issues__3.json": "two issues handled, then both duplicated after the tenant follows up",
    "P01-aircon-leak__1.json": "ambiguous keyword: aircon chosen, rejected, asked again and again",
}


@pytest.mark.parametrize("name", sorted(CLASSES))
def test_recorded_failure_reproduces(tmp_path, name):
    r = replay(CASES / name, tmp_path, slot=6)
    assert r["reproduced"], (CLASSES[name], r)
