# Where failed rental shifts went wrong: decisive steps by branching

Written by scripts/decisive.py from the stored runs, no model calls. Reference policy `careful`, 60 extra steps, judge v2. A run is cut at step k (its first k actions kept) and the reference finishes the shift; see the script docstring for the definitions.

| arm | runs | failed shifts | of them recoverable at the end (stopped / out of time) | irreversible | failed tickets | recoverable (stopped / out of time) | irreversible |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ds-rental-all | 30 | 27 | 9 / 8 | 10 | 40 | 17 / 13 | 10 |
| ds-rental-approval | 30 | 27 | 4 / 4 | 19 | 40 | 9 / 17 | 14 |
| ds-rental-base | 30 | 27 | 4 / 1 | 22 | 36 | 15 / 8 | 13 |
| ds-rental-code | 30 | 23 | 10 / 7 | 6 | 31 | 14 / 11 | 6 |
| ds-rental-code-r2 | 30 | 16 | 5 / 9 | 2 | 15 | 7 / 6 | 2 |
| ds-rental-code-r3 | 30 | 19 | 7 / 7 | 5 | 22 | 9 / 8 | 5 |
| ds-rental-guided | 30 | 24 | 5 / 10 | 9 | 28 | 10 / 10 | 8 |
| ds-rental-guided-r2 | 30 | 22 | 9 / 9 | 4 | 25 | 11 / 11 | 3 |
| ds-rental-guided-r3 | 30 | 23 | 6 / 10 | 7 | 39 | 11 / 20 | 8 |
| ds-rental-prompt | 30 | 23 | 10 / 3 | 10 | 40 | 18 / 10 | 12 |

## Irreversible ticket failures, all arms

- 81 tickets. Decisive action on the same ticket: 41; on another ticket: 40.
- Steps from the ticket's arrival to the decisive action: median 8, quartiles -8 to 14.
- Decisive action (tool, rule broken at that step if any): reply / facts_from_records 20, schedule_viewing 12, get_room 10, find_contract 9, get_ticket 7, get_tenant 6, send_payment_reminder 5, reply 4, query 2, send_contract / contract_matches 2, reply / tenant_scope 1, answer 1.
- Decisive action that changes nothing in the world (a read or a note): 36, of them on an urgent repair 36. On an urgent repair this is the step after which the work order can no longer come within the deadline: the clock, not the read, decided it. Elsewhere the cut point made the difference (the reference joins at a slightly different moment and does worse): attribution noise from the reference policy, not an agent mistake.
- By request type (irreversible / recoverable): bill_question 0/2, biz_query 0/16, contract_check 3/24, cross_org 1/5, deposit_pressure 18/4, lead_price 1/10, move_out 0/22, privacy 0/6, reminder 5/4, repair 40/4, viewing 12/70, waiver 1/68.

## Checks

- Reference could not succeed from step 0 on: 0 units (left out).
- Monotonicity, full scan of every cut on 10 runs: 12 breaks (a cut that helps again after one that did not).
- Runs whose rebuilt prefix differed from the stored one: 0.
