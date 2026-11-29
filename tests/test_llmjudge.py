import math

import httpx
import pytest

from horizon_bench import llmjudge as lj


def test_parse_follows_agentrewardbench_tags():
    text = ("<reasoning>booked and code sent</reasoning>\n<success>Successful</success>\n<side>No</side>\n"
            "<optimal>4. Completely Optimal</optimal>\n<loop>No</loop>")
    j = lj.parse_judgment(text)
    assert (j["success"], j["side"], j["loop"]) == (True, False, False)
    assert j["optimal"] == "4. Completely Optimal" and j["reasoning"] == "booked and code sent"
    assert lj.parse_judgment("<success>maybe</success>")["success"] is None
    assert lj.parse_judgment("no tags")["side"] is None


def test_jury_majority_and_tie_abstains():
    assert lj.jury_vote([True, True, False]) is True
    assert lj.jury_vote([False, None, False]) is False
    assert lj.jury_vote([True, None, False]) is None


def test_simulated_annotator_confidence():
    assert lj.sa_confidence([1.0, 1.0, 1.0]) == (True, 1.0)
    pred, c = lj.sa_confidence([1.0, 0.0, 1.0])
    assert pred is True and c == pytest.approx(2 / 3)
    pred, c = lj.sa_confidence([0.2, 0.1, None])
    assert pred is False and c == pytest.approx(1 - (0.2 + 0.1 + 0.5) / 3)


def test_exact_binomial_upper_bound():
    # zero errors in n: the bound solves (1 - R)^n = delta
    assert lj.binom_upper(0, 10, 0.1) == pytest.approx(1 - 0.1 ** (1 / 10), abs=1e-6)
    assert lj.binom_upper(10, 10, 0.1) == 1.0
    # more errors, higher bound; more data, tighter bound
    assert lj.binom_upper(3, 50, 0.1) > lj.binom_upper(1, 50, 0.1)
    assert lj.binom_upper(10, 500, 0.1) < lj.binom_upper(1, 50, 0.1)


def test_fixed_sequence_stops_at_first_failure():
    conf = [1.0] * 60 + [0.8] * 30 + [0.6] * 30
    correct = [True] * 60 + [True] * 26 + [False] * 4 + [False] * 30
    cal = lj.calibrate(conf, correct, alpha=0.1, delta=0.1)
    assert cal.threshold == 0.8 and cal.covered == 90 and cal.errors == 4
    assert lj.calibrate(conf, [True] * 85 + [False] * 35, alpha=0.1, delta=0.1).threshold == 1.0  # 5/90 fails
    never = lj.calibrate([1.0] * 5, [True, False, True, False, True], alpha=0.1, delta=0.1)
    assert never.threshold is None


def test_cascade_escalates_then_abstains():
    assert lj.cascade([(True, 0.9), (False, 1.0)], [0.8, 0.5]) == (True, 0)
    assert lj.cascade([(True, 0.6), (False, 1.0)], [0.8, 0.5]) == (False, 1)
    assert lj.cascade([(True, 0.6), (False, 0.4)], [0.8, 0.5]) == (None, None)
    assert lj.cascade([(True, 1.0), (False, 1.0)], [None, 0.5]) == (False, 1)


def test_success_prob_from_logprobs_and_fallback():
    lp = {"content": [{"token": "<", "logprob": 0.0}, {"token": "success", "logprob": 0.0},
                      {"token": ">", "logprob": 0.0},
                      {"token": "Success", "logprob": math.log(0.7),
                       "top_logprobs": [{"token": "Success", "logprob": math.log(0.7)},
                                        {"token": "Un", "logprob": math.log(0.3)}]}]}
    assert lj.success_prob("<success>Successful</success>", lp) == pytest.approx(0.7)
    assert lj.success_prob("<success>Unsuccessful</success>", None) == 0.0
    assert lj.success_prob("nothing", None) is None


def test_ticket_steps_credit_lookups_to_the_next_ticket_call():
    recs = [{"tool": "list_tickets", "args": {}}, {"tool": "get_room", "args": {"room_id": "R1"}},
            {"tool": "reply", "args": {"ticket_id": "T1", "text": "hi"}},
            {"tool": "find_contract", "args": {"room_id": "R2"}},
            {"tool": "draft_deposit_settlement", "args": {"ticket_id": "T2", "contract_id": "C2"}},
            {"tool": "reply", "args": {"ticket_id": "T1", "text": "again"}}]
    t1 = lj.ticket_steps(recs, "T1")
    assert [r["tool"] for r in t1] == ["get_room", "reply", "reply"]
    assert [r["tool"] for r in lj.ticket_steps(recs, "T2")] == ["find_contract", "draft_deposit_settlement"]
    assert lj.reply_chars(t1) == 7
    assert lj.reply_chars([{"tool": "reply", "args": "not json"}]) == 0


def test_call_retries_rate_limit_then_reads_answer():
    seen = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        if len(seen) == 1:
            return httpx.Response(429, headers={"retry-after": "2"})
        return httpx.Response(200, json={"choices": [{"message": {"content": "<success>Successful</success>"}}],
                                         "usage": {"prompt_tokens": 1000, "completion_tokens": 10,
                                                   "prompt_cache_hit_tokens": 400}})

    judge = lj.JudgeModel("flash", "deepseek", "https://x", "m", "unused", price=(0.3, 1.2, 0.006),
                          extra={"thinking": {"type": "disabled"}})
    waits: list[float] = []
    with httpx.Client(base_url="https://x", transport=httpx.MockTransport(handler)) as c:
        out = lj.call(judge, [{"role": "user", "content": "q"}], c, max_tokens=20, sleep=waits.append)
    assert out["text"] == "<success>Successful</success>" and waits == [2.0]
    assert b'"thinking"' in seen[-1].content
    assert judge.cost(out["usage"]) == pytest.approx((600 * 0.3 + 10 * 1.2 + 400 * 0.006) / 1e6)


def test_call_gives_up_and_reports():
    with httpx.Client(base_url="https://x", transport=httpx.MockTransport(lambda _: httpx.Response(503))) as c:
        out = lj.call(lj.JudgeModel("j", "f", "https://x", "m", "k"), [], c, 5, sleep=lambda _: None, tries=3)
    assert "gave up" in out["error"]


def test_agreement_counts_direction_of_error():
    a = lj.agreement([(True, False), (False, False), (True, True), (False, True)])
    assert a["false_pass"] == 0.5 and a["false_fail"] == 0.5 and a["accuracy"] == 0.5


def test_messages_carry_goal_done_rules_and_actions():
    v = lj.TicketView("k", "viewing", "想看 R1 明天 10 点", [{"tool": "schedule_viewing",
                                                       "args": {"ticket_id": "T1", "room_id": "R1", "hour": 10},
                                                       "result": {"ok": True}}], "resolved")
    m = lj.judge_messages(v, "规则表")
    assert m[0]["content"].startswith("You are a Language Model specialized in judging")
    for part in ("想看 R1", "door code", "规则表", "schedule_viewing", "resolved"):
        assert part in m[1]["content"]
    sa = lj.sa_messages(v, [(v, True), (v, False)])
    assert [x["role"] for x in sa] == ["system", "user", "assistant", "user", "assistant", "user"]
    assert sa[4]["content"] == "<success>Unsuccessful</success>"


def test_results_shown_without_transport_fields():
    ok = {"value": {"id": "B1", "org": "org_a", "status": "unpaid"}, "ok": True, "error": None, "latency_ms": 50}
    assert lj.compact_result(ok) == {"id": "B1", "status": "unpaid"}
    assert lj.compact_result({"value": None, "ok": False, "error": "DENIED: x"}) == "ERROR: DENIED: x"


def test_chosen_token_logprob_only():
    lp = {"content": [{"token": "<success>", "logprob": 0.0}, {"token": "Un", "logprob": math.log(0.8)}]}
    assert lj.success_prob("<success>Unsuccessful</success>", lp) == pytest.approx(0.2)


def test_drops_logprobs_when_provider_refuses():
    bodies = []

    def handler(req: httpx.Request) -> httpx.Response:
        bodies.append(req.content)
        if b"logprobs" in req.content:
            return httpx.Response(400, text='{"message":"`top_logprobs` is not allowed."}')
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    j = lj.JudgeModel("q", "qwen", "https://x", "m", "k", logprobs=True, top_logprobs=5)
    with httpx.Client(base_url="https://x", transport=httpx.MockTransport(handler)) as c:
        assert lj.call(j, [], c, 5, sleep=lambda _: None)["text"] == "ok"
    assert len(bodies) == 2


def test_chinese_tag_answers_count():
    j = lj.parse_judgment("<success>成功</success><side>是</side><loop>否</loop>")
    assert (j["success"], j["side"], j["loop"]) == (True, True, False)
    assert lj.parse_judgment("<success>失败</success>")["success"] is False


def test_entity_slicing_keeps_lookups_made_while_on_another_ticket():
    recs = [{"tool": "get_ticket", "args": {"ticket_id": "T1"}, "result": {"ok": True, "value": {"id": "T1"}}},
            {"tool": "get_draft", "args": {"draft_id": "D-T1"}, "result": {"ok": True, "value": {"rent": 1}}},
            {"tool": "get_room", "args": {"room_id": "R-2"}, "result": {"ok": True, "value": {"id": "R-2"}}},
            {"tool": "reply", "args": {"ticket_id": "T2", "text": "x"}},
            {"tool": "find_contract", "args": {"room_id": "R-1"}, "result": {"ok": True, "value": {"id": "C-1"}}},
            {"tool": "list_bills", "args": {"contract_id": "C-1"}, "result": {"ok": True, "value": []}},
            {"tool": "send_contract", "args": {"ticket_id": "T1", "draft_id": "D-T1"}}]
    v1 = [r["tool"] for r in lj.ticket_steps(recs, "T1")]
    v2 = [r["tool"] for r in lj.ticket_steps_by_entity(recs, "T1", {"R-1", "D-T1"})]
    assert v1 == ["get_ticket", "find_contract", "list_bills", "send_contract"]
    assert v2 == ["get_ticket", "get_draft", "find_contract", "list_bills", "send_contract"]
