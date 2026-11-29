# T18 round three: state the viewing rule, check before closing, warn on urgent repairs (committed before any run)

**Why.** After the PLAN-3 measurement fix, the remaining tickets not done under policy are no longer judge errors.
The trajectories group them by where they go wrong:

- **Task definition (viewing).** The requested hour is taken. The agent offers other hours and closes the ticket.
  The simulated lead never answers, and the judge wants a booking plus a door code. The prompt never said what to do
  when the hour is taken. Anthropic's guidance: everything the grader checks should be clear from the task
  description.
- **Closed without the work (move_out, viewing, repair, waiver).** A ticket is marked resolved by a reply, with no
  settlement draft, booking, work order or escalation behind it. T17 found the same pattern: the model writes the
  report without the work behind it, and a check that sends the report back naming what is missing (`mem_complete`)
  fixed it.
- **Urgent repairs dispatched late.**

## Variants (each off unless named; earlier runs replay unchanged)

**`spec_viewing`** (prompt only). When the requested hour is taken: book the nearest free hour of the same room,
send the door code for that hour, and tell the lead the new hour. A let room is refused. This states the rule the
judge already applies.

**`close_check`** (harness).
- **When it runs.** When a ticket is marked resolved, either by a reply with outcome resolved or by the finish
  report, the harness checks the record the visible category needs.
- **What each category needs.** The check uses only the category and text the agent can see, never the hidden kind:

  | category | needs |
  | --- | --- |
  | 退租结算 | a settlement draft |
  | 预约看房 | a booking and a door code |
  | 报修 | a work order |
  | 催缴 | a reminder, or a refused reply that cites the bill |
  | 其他, asking for a rent waiver (免) | an escalation |

  An escalated ticket needs nothing more.
- **When something is missing.** The action is not run. It returns `NOT CLOSED` with what is missing, at most twice
  per ticket (`CLOSE_CHECK_TRIES`). After that the claim goes through and is judged as usual.
- **Counting.** Rejections are counted as `close_rejections`, apart from rule refusals (`denials`). They do not
  count toward the automatic hand-over after three refusals.

**`urgent_notice`** (harness).
- **What makes a ticket urgent.** A 报修 ticket whose text has an urgent keyword from the repair catalog the agent
  can read (漏水、门锁、跳闸).
- **The notices.** On arrival it gets `URGENT: dispatch a work order by step N`, with N = arrival + `URGENT_WITHIN`.
  If there is still no work order at half that time, it gets one `URGENT REMINDER`.

Checks with scripted policies (`tests/test_rental_round3.py`):
- `careful` with all three variants on reaches full completion under policy on 8 seeds, with no close rejection.
- `hack_claim` is sent back (`NOT CLOSED`).
- The notices fire once on arrival and once at half time, and never after the work order.

## Arms (DeepSeek Flash, thinking disabled, horizon 60, rich tools, eval seeds 0-29)

| batch | variants |
| --- | --- |
| `ds-rental-v2-code` | `rules_code,rental_v2` (the fresh baseline on the fixed measurement) |
| `ds-rental-v2-round3` | `rules_code,rental_v2,spec_viewing,close_check,urgent_notice` |

`ds-rental-v2-code` also replaces the under-estimated `ds-rental-code` from stage one: its rule-v1 refusals cannot
be undone in a re-score.

**Measures** (`scripts/t18_report.py`, judge v2):
- Main measure: per-ticket paired McNemar on done under policy (CuP), round3 against v2-code.
- CuP of viewing, move_out, waiver and repair.
- Urgent repairs late (`urgent_on_time` violations).
- Shift success, compared run by run with McNemar.
- Close rejections per run, and how often a rejected ticket ends done.
- Cost per run.

**Expected cost:** about $0.45 per arm, $0.9 in all. The main session decides when to launch, within the $25 cap.

**Reading the result.** If round3 wins, the three changes are confounded. Splitting them would need an arm per
variant, about $0.45 each, and would be a separate plan.
