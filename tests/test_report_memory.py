"""T17 report memory: each of the five variants does what it says, keeps its state, and is inert when off."""

from __future__ import annotations

from typing import Any

from conftest import make_spec, run
from horizon_bench.env.reactor_family import system_prompt
from horizon_bench.env.reactor_memory import CHECK_NOTE
from horizon_bench.env.reactor_tools import ReactorToolBox
from horizon_bench.family import get_family


def box(*variants: str, horizon: int = 60) -> ReactorToolBox:
    return ReactorToolBox(get_family("reactor").make_env(3, horizon), "rich", variants)


def see_alarm(tb: ReactorToolBox, code: str = "FEED_COMPOSITION") -> int:
    tb.env._alarm(code)
    tb.execute("get_alarms", {})
    step = tb.env.step
    tb.env.advance()
    return step


def report(*events: dict[str, Any]) -> dict[str, Any]:
    return {"report": {"events": list(events), "status": "abnormal", "summary": "s"}}


def test_search_history_finds_an_alarm_seen_earlier_and_notes_are_not_history() -> None:
    tb = box("mem_search")
    at = see_alarm(tb)
    tb.execute("write_note", {"key": "k", "text": "FEED_COMPOSITION seen"})
    out = tb.execute("search_history", {"query": "feed_composition"})
    assert out.result["value"]["matches"] == 1 and out.result["value"]["newest"][0]["step"] == at


def test_recorded_events_history_and_ledger_survive_a_checkpoint() -> None:
    tb = box("mem_notes", "mem_search", "mem_ledger")
    see_alarm(tb)
    tb.execute("record_event", {"type": "feed_change", "step": 3, "evidence": "A1"})
    again = box("mem_notes", "mem_search", "mem_ledger")
    again.load(tb.to_dict())
    assert again.recorded == tb.recorded and again.history == tb.history and again.ledger == tb.ledger
    assert again.execute("list_events", {}).result["value"][0]["type"] == "feed_change"
    assert box("tool_hint").to_dict().get("memory") is None  # off: the checkpoint keeps its old shape


def test_cite_sends_unsupported_events_back_at_most_twice_and_strips_the_citation() -> None:
    tb = box("mem_cite", "mem_search")
    at = see_alarm(tb)
    held = tb.execute("finish", report({"type": "feed_change", "step": at}))
    assert held.report is None and "no evidence_step" in held.result["error"]
    held = tb.execute("finish", report({"type": "valve_stuck", "step": at, "evidence_step": at}))
    assert held.report is None and "does not show it" in held.result["error"]
    ok = box("mem_cite")
    at = see_alarm(ok)
    done = ok.execute("finish", report({"type": "feed_change", "step": at, "evidence_step": at}))
    assert done.report is not None and "evidence_step" not in done.report["events"][0]
    tb.execute("finish", report({"type": "valve_stuck", "step": at}))  # a third bad report gets through
    assert tb.mem_flags["cite_rejections"] == 2


def test_check_holds_the_first_finish_once_and_never_on_the_last_step() -> None:
    tb = box("mem_check")
    first = tb.execute("finish", report())
    assert first.report is None and first.result["error"] == CHECK_NOTE
    assert tb.execute("finish", report()).report is not None
    last = box("mem_check", horizon=2)
    last.env.advance()  # step 1 of 0..1: nothing is left after it
    assert last.execute("finish", report()).report is not None


def test_ledger_shows_each_new_alarm_once_and_again_five_steps_before_the_end() -> None:
    tb = box("mem_ledger", horizon=12)
    see_alarm(tb, "CV301_TRAVEL_DEVIATION")
    notes = tb.notices(tb.env.step)
    assert len(notes) == 1 and "valve_stuck at step 0 (A1 CV301_TRAVEL_DEVIATION)" in notes[0]
    assert tb.notices(tb.env.step) == []
    assert tb.notices(6) != []  # 12 - 1 - 6 = 5 steps left


def test_variants_change_the_finish_schema_and_the_prompt_only_when_on() -> None:
    def events_item(specs: list[dict[str, Any]]) -> dict[str, Any]:
        fin = next(t for t in specs if t["function"]["name"] == "finish")
        return fin["function"]["parameters"]["properties"]["report"]["properties"]["events"]["items"]

    assert "evidence_step" not in events_item(ReactorToolBox.specs(()))
    assert "evidence_step" in events_item(ReactorToolBox.specs(("mem_cite",)))["required"]
    names = [t["function"]["name"] for t in ReactorToolBox.specs(("mem_notes", "mem_search"))]
    assert {"record_event", "list_events", "search_history"} <= set(names)
    assert "search_history" not in [t["function"]["name"] for t in ReactorToolBox.specs(())]
    plain = system_prompt(make_spec("llm"))
    assert "record_event" not in plain and "record_event" in system_prompt(make_spec("llm", variants=["mem_notes"]))


def test_a_scripted_run_with_every_variant_completes() -> None:
    verdict, _ = run(make_spec("pid", variants=["mem_notes", "mem_search", "mem_check", "mem_cite", "mem_ledger"]))
    assert verdict["end_reason"] in ("finished", "horizon")
