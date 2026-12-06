"""Few-shot drift mechanism: off by default (bytes unchanged), on = same data, different text from turn to turn."""

import json

from repair_e2e import agent as agent_mod
from repair_e2e import config, guards

BILL = {"status_code": 200, "body": [{"id": "B-1", "month": "2026-10", "total": 3231, "status": "paid"}]}
ITEMS = {"as_of": "t", "work_orders": [{"id": "W-1", "category": "drain", "label": "下水堵塞", "status": "done"}],
         "approvals": []}


def test_variation_keeps_the_data_and_changes_the_text():
    texts = {json.dumps(guards.vary(BILL, t), ensure_ascii=False) for t in range(4)}
    assert len(texts) > 1
    for t in range(6):
        assert guards.vary(BILL, t) == BILL  # equal as data
    assert guards.vary(BILL, 3) == guards.vary(BILL, 3)  # deterministic in the turn number
    assert list(guards.vary({"a": 1, "b": 2, "c": 3}, 1)) == ["b", "c", "a"]


def test_records_block_is_identical_when_off_and_rotates_when_on(monkeypatch):
    monkeypatch.setattr(config, "VARIATION", False)
    off = {agent_mod.context_text(ITEMS, t) for t in range(5)}
    assert len(off) == 1
    monkeypatch.setattr(config, "VARIATION", True)
    on = [agent_mod.context_text(ITEMS, t) for t in range(5)]
    assert len(set(on)) > 1
    for text in on:
        assert text.startswith(agent_mod.CONTEXT_MARK)
        body = json.loads(text.split("\n", 1)[1])
        assert body["work_orders"][0]["id"] == "W-1" and body["as_of"] == "t"
