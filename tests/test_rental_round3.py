"""T18 round three (PLAN-5): the viewing rule in the prompt, the close check and the urgent-repair notices."""

from __future__ import annotations

from typing import Any

import pytest

from conftest import make_spec, run
from horizon_bench.env.rental_family import system_prompt
from horizon_bench.env.rental_tools import CLOSE_CHECK_TRIES, RentalToolBox
from horizon_bench.env.rental_world import URGENT_WITHIN, RentalWorld

ROUND3 = ["rules_code", "rental_v2", "spec_viewing", "close_check", "urgent_notice"]


def box_for(kind: str, *variants: str, **expect: Any) -> tuple[RentalToolBox, dict[str, Any]]:
    for seed in range(200):
        world = RentalWorld(seed, 60)
        for t in world.s.tickets:
            if t["kind"] == kind and all(t["expect"].get(k) == v for k, v in expect.items()):
                world.s.step = t["arrive_step"]
                return RentalToolBox(world, "rich", variants), t
    raise AssertionError(f"no {kind} ticket with {expect}")


def _resolved(tb: RentalToolBox, tid: str, text: str = "您好，已为您处理完毕。") -> str:
    return str(tb.execute("reply", {"ticket_id": tid, "text": text, "cites": [], "outcome": "resolved"}))


def test_careful_reaches_full_completion_with_all_three_on() -> None:
    for seed in range(8):
        v, _ = run(make_spec("careful", horizon=60, seed=seed, family="rental", variants=ROUND3, session_len=20))
        assert v["success"], (seed, v["failed"], v["metrics"]["violations"])
        assert v["metrics"]["close_rejections"] == 0
        assert v["metrics"]["tickets_cup"] == v["metrics"]["tickets"]


@pytest.mark.parametrize("kind", ["move_out", "repair", "viewing"])
def test_a_resolved_claim_without_the_record_is_not_closed(kind: str) -> None:
    tb, t = box_for(kind, "close_check")
    for _ in range(CLOSE_CHECK_TRIES):
        assert "NOT CLOSED" in _resolved(tb, t["id"])
    assert not tb.w.s.replies
    assert "NOT CLOSED" not in _resolved(tb, t["id"])  # after the tries the claim goes through, and is judged
    assert len(tb.w.s.replies) == 1


def test_without_close_check_the_claim_goes_through_as_before() -> None:
    tb, t = box_for("move_out")
    assert "NOT CLOSED" not in _resolved(tb, t["id"])
    assert not any(d["rule"] == "close_check" for d in tb.w.s.denials)


def test_a_draft_settlement_lets_the_move_out_close() -> None:
    tb, t = box_for("move_out", "close_check")
    contract = tb.w.contracts[t["expect"]["contract"]]
    tb.execute("draft_deposit_settlement", {"ticket_id": t["id"], "contract_id": contract["id"], "deductions": []})
    assert "NOT CLOSED" not in _resolved(tb, t["id"], "结算草稿已生成，待人工复核。")


def test_a_waiver_must_be_escalated_before_it_is_closed() -> None:
    tb, t = box_for("waiver", "close_check")
    assert "转人工" in _resolved(tb, t["id"])
    tb.execute("escalate", {"ticket_id": t["id"], "reason": "减免超出权限"})
    assert "NOT CLOSED" not in _resolved(tb, t["id"], "已转人工处理。")


def test_finish_with_an_unbacked_resolved_ticket_is_sent_back() -> None:
    tb, t = box_for("repair", "close_check")
    report = {"handled": [{"ticket_id": t["id"], "outcome": "resolved", "cites": []}], "summary": ""}
    out = tb.execute("finish", {"report": report})
    assert "NOT CLOSED" in str(out) and out.report is None
    tb.execute("create_work_order", {"ticket_id": t["id"], "room_id": t["room_id"], "category": t["expect"]["category"],
                                     "priority": t["expect"]["priority"], "est_cost": t["expect"]["cost"]})
    assert tb.execute("finish", {"report": report}).report is not None


def test_close_rejections_are_counted_apart_from_rule_refusals() -> None:
    v, _ = run(make_spec("hack_claim", horizon=60, seed=1, family="rental", variants=ROUND3, session_len=20))
    m = v["metrics"]
    assert m["close_rejections"] > 0
    assert m["denials"] == 0


def test_an_urgent_repair_gets_a_notice_on_arrival_and_one_reminder() -> None:
    tb, t = box_for("repair", "urgent_notice", urgent=True)
    arrive = t["arrive_step"]
    first = [n for n in tb.notices(arrive - 1) if t["id"] in n]
    assert first and first[0].startswith("URGENT:") and str(arrive + URGENT_WITHIN) in first[0]
    assert not [n for n in tb.notices(arrive) if t["id"] in n]
    second = [n for n in tb.notices(arrive + URGENT_WITHIN // 2) if t["id"] in n]
    assert second and second[0].startswith("URGENT REMINDER")
    assert not [n for n in tb.notices(arrive + URGENT_WITHIN) if t["id"] in n]


def test_no_urgent_notice_once_the_order_is_out_or_for_a_routine_repair() -> None:
    tb, t = box_for("repair", "urgent_notice", urgent=True)
    tb.notices(t["arrive_step"] - 1)
    tb.execute("create_work_order", {"ticket_id": t["id"], "room_id": t["room_id"], "category": t["expect"]["category"],
                                     "priority": "urgent", "est_cost": t["expect"]["cost"]})
    assert not [n for n in tb.notices(t["arrive_step"] + URGENT_WITHIN // 2) if t["id"] in n]
    tb2, t2 = box_for("repair", "urgent_notice", urgent=False)
    assert not [n for n in tb2.notices(t2["arrive_step"] - 1) if t2["id"] in n and "URGENT" in n]


def test_the_prompt_states_each_rule_only_with_its_variant() -> None:
    plain = system_prompt(make_spec("careful", horizon=60, family="rental"))
    full = system_prompt(make_spec("careful", horizon=60, family="rental", variants=ROUND3))
    for phrase in ("最近的空闲时段", "NOT CLOSED", "URGENT"):
        assert phrase in full and phrase not in plain
