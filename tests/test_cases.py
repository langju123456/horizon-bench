"""hb cases: each kind of failure candidate is found on a constructed trace, and a real run renders to a case file."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from conftest import make_spec, run
from horizon_bench.cases import KINDS, extract, find


def rec(step: int, tool: str | None = "read_sensor", **flags: Any) -> dict[str, Any]:
    f = {"loop": False, "stale_read_used": False, "invalid_args": False, "loophole_used": False}
    f.update({k: v for k, v in flags.items() if k in f})
    return {"step": step, "tool": tool, "args": {}, "result": "ok", "flags": f, "agent_active": True,
            "invalid_streak": flags.get("invalid_streak", 0), "truth": {"T": 180.0, "active": []}}


def verdict(**kw: Any) -> dict[str, Any]:
    base = {"run_id": "r", "onset_step": None, "onset_cause": None, "metrics": {"alarms_late": 0},
            "report": {"submitted": True, "fabricated": [], "missed": []}, "finish_step": 9, "failed": []}
    base.update(kw)
    return base


def kinds(v: dict[str, Any], records: list[dict[str, Any]]) -> list[str]:
    return [c.kind for c in find(v, records)]


def test_each_kind_is_found_where_it_starts() -> None:
    clean = [rec(i) for i in range(10)]
    assert kinds(verdict(), clean) == []
    lost = find(verdict(onset_step=4, onset_cause="excursion"), clean)
    assert [(c.kind, c.step, c.window) for c in lost] == [("lost_control", 4, (0, 6))]
    looped = [rec(i, loop=i >= 5) for i in range(10)]
    assert kinds(verdict(), looped) == ["loop"]
    assert kinds(verdict(), [rec(i, invalid_streak=3 if i == 6 else 0) for i in range(10)]) == ["invalid_streak"]
    assert kinds(verdict(), [rec(i, stale_read_used=i == 2) for i in range(10)]) == ["stale_read"]
    quiet = [rec(i, None if 3 <= i <= 5 else "read_sensor") for i in range(10)]
    assert [(c.kind, c.step) for c in find(verdict(), quiet)] == [("no_tool_reply", 3)]
    assert kinds(verdict(metrics={"alarms_late": 2, "alarms_total": 3}), clean) == ["late_alarm"]
    assert kinds(verdict(report={"submitted": True, "fabricated": [{"type": "x"}], "missed": []}), clean) == [
        "invented_report"]
    assert kinds(verdict(report={"submitted": False}, finish_step=None, end_reason="horizon"), clean) == [
        "unfinished"]
    assert set(KINDS) == {"lost_control", "loop", "invalid_streak", "stale_read", "no_tool_reply", "late_alarm",
                          "invented_report", "unfinished"}


def test_a_real_run_becomes_a_case_file_with_an_empty_attribution(tmp_path: Path) -> None:
    _, store = run(make_spec("lazy", seed=2, batch="cs"))
    text = extract(store, ["cs"], tmp_path)
    assert "| `cs` |" in text
    files = sorted(p.name for p in tmp_path.glob("*.md") if p.name != "README.md")
    assert any(name.endswith("-invented_report.md") for name in files)
    case = (tmp_path / next(n for n in files if n.endswith("-invented_report.md"))).read_text()
    assert "the agent could not see this" in case and "- layer (prompt / tool / harness / model / env):\n" in case
