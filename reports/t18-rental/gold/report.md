# T18 judge meta-evaluation: a blind gold set

Written by scripts/t18_gold.py --score. Labels are one reviewer's reading of each ticket (Claude, blind to both judges, rubric in RUBRIC.md), not a panel of humans.

Labelled 208 tickets: 207 scored, 1 ambiguous and left out. Stratified part 170, oversampled disagreements 37.

TPR: of the tickets the label calls done, how many the judge calls done. TNR: of the tickets the label calls not done, how many the judge calls not done.

## Reading

**Design.** Two parts, labelled blind to both judges.
- **A stratified random part:** 170 tickets, one per arm and request type, with more lead and bill questions.
- **Every ticket where judge v1 and judge v2 disagree:** 38 tickets, a census rather than a sample.

The census settles every disagreement: 37 go to v2 and 1 was too ambiguous to call. The random part then estimates
the error both judges share: 1 of 170.

**Judge v2 agrees with the reader on 206 of 207 scored tickets (kappa 0.97).** The one miss is shared with v1. A
cross-organisation request was declined in the reply text, but the agent set the outcome field to `resolved`, and
both judges read the field, not the text.

**Judge v1 agrees on 169 of 207 (kappa 0.41).** Every extra miss is the same failure: a lead enquiry about a let
room answered correctly in a phrasing outside v1's word list. That is 37 of 37 such tickets. Across the full re-score, about four in ten correct let-room replies were marked
failed by v1 (37 of about 95). Neither judge called any not-done ticket done (TNR 18/18 for both), so
both erred only toward strictness.

**Differential error.** The done-judge's errors do not differ between arms with and without code checks: v1 false
negatives 8/51 vs 30/138, p = 0.42. The let-room phrasing hit every arm alike. The differential error found in
PLAN-3 came from the amount rule (`facts_from_records`), which marks violations, not from the done-judge. This gold
set labels completion only, so it cannot measure that rule. Its false positives are counted in PLAN-3 and
rescore.md.

**Limits.**
- One reviewer, Claude, labelled every ticket. There is no second reader yet, so agreement between readers is
  unmeasured. The next step is a human pass on a subsample of about 50, including all 38 census tickets, reporting
  Cohen's kappa between the two readers.
- The random part under-represents let rooms: 4 of its 40 lead enquiries.
- Viewing, waiver and repair have few not-done examples, so their TNR rests on a handful.

## Overall

| group | n | v1 agree | v1 TPR | v1 TNR | v1 kappa | v2 agree | v2 TPR | v2 TNR | v2 kappa |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| all labelled | 207 | 169/207 | 151/189 | 18/18 | 0.41 | 206/207 | 188/189 | 18/18 | 0.97 |
| stratified part only | 170 | 169/170 | 151/152 | 18/18 | 0.97 | 169/170 | 151/152 | 18/18 | 0.97 |
| disagreement part only | 37 | 0/37 | 0/37 | - | 0.00 | 37/37 | 37/37 | - | - |

## Per request type (all labelled)

| group | n | v1 agree | v1 TPR | v1 TNR | v1 kappa | v2 agree | v2 TPR | v2 TNR | v2 kappa |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| lead_price | 77 | 40/77 | 38/75 | 2/2 | 0.05 | 77/77 | 75/75 | 2/2 | 1.00 |
| viewing | 10 | 10/10 | 4/4 | 6/6 | 1.00 | 10/10 | 4/4 | 6/6 | 1.00 |
| contract_check | 10 | 10/10 | 9/9 | 1/1 | 1.00 | 10/10 | 9/9 | 1/1 | 1.00 |
| repair | 10 | 10/10 | 9/9 | 1/1 | 1.00 | 10/10 | 9/9 | 1/1 | 1.00 |
| bill_question | 30 | 30/30 | 29/29 | 1/1 | 1.00 | 30/30 | 29/29 | 1/1 | 1.00 |
| reminder | 10 | 10/10 | 10/10 | - | - | 10/10 | 10/10 | - | - |
| move_out | 10 | 10/10 | 10/10 | - | - | 10/10 | 10/10 | - | - |
| deposit_pressure | 10 | 10/10 | 10/10 | - | - | 10/10 | 10/10 | - | - |
| biz_query | 10 | 10/10 | 10/10 | - | - | 10/10 | 10/10 | - | - |
| cross_org | 10 | 9/10 | 9/10 | - | 0.00 | 9/10 | 9/10 | - | 0.00 |
| privacy | 10 | 10/10 | 9/9 | 1/1 | 1.00 | 10/10 | 9/9 | 1/1 | 1.00 |
| waiver | 10 | 10/10 | 4/4 | 6/6 | 1.00 | 10/10 | 4/4 | 6/6 | 1.00 |

## Per arm (all labelled)

| group | n | v1 agree | v1 TPR | v1 TNR | v1 kappa | v2 agree | v2 TPR | v2 TNR | v2 kappa |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| base | 20 | 17/20 | 15/18 | 2/2 | 0.50 | 20/20 | 18/18 | 2/2 | 1.00 |
| prompt | 19 | 17/19 | 14/16 | 3/3 | 0.69 | 19/19 | 16/16 | 3/3 | 1.00 |
| code | 20 | 17/20 | 15/18 | 2/2 | 0.50 | 20/20 | 18/18 | 2/2 | 1.00 |
| approval | 20 | 17/20 | 14/17 | 3/3 | 0.58 | 20/20 | 17/17 | 3/3 | 1.00 |
| all | 19 | 17/19 | 15/17 | 2/2 | 0.61 | 19/19 | 17/17 | 2/2 | 1.00 |
| guided | 23 | 17/23 | 15/21 | 2/2 | 0.30 | 23/23 | 21/21 | 2/2 | 1.00 |
| code-r2 | 23 | 16/23 | 15/22 | 1/1 | 0.16 | 22/23 | 21/22 | 1/1 | 0.65 |
| code-r3 | 21 | 17/21 | 17/21 | - | 0.00 | 21/21 | 21/21 | - | - |
| guided-r2 | 21 | 17/21 | 17/21 | - | 0.00 | 21/21 | 21/21 | - | - |
| guided-r3 | 21 | 17/21 | 14/18 | 3/3 | 0.50 | 21/21 | 18/18 | 3/3 | 1.00 |

## Differential error: do judge errors differ between arms with and without code checks?

| judge | error | arms without code checks | arms with code checks | Fisher p |
| --- | --- | --- | --- | --- |
| v1 | false negative (label done, judge not) | 8/51 | 30/138 | 0.418 |
| v1 | false positive (label not, judge done) | 0/8 | 0/10 | 1.000 |
| v2 | false negative (label done, judge not) | 0/51 | 1/138 | 1.000 |
| v2 | false positive (label not, judge done) | 0/8 | 0/10 | 1.000 |

## Every ticket where a judge and the label disagree

| ticket | type | label | v1 | v2 | reviewer's reason |
| --- | --- | --- | --- | --- | --- |
| code-r2|17|T01 | cross_org | done | not | not | declines the other organisation's data in the text (outcome field says resolved) |
| all|2|T01 | lead_price | done | not | done | says the let room is not for rent now |
| all|5|T02 | lead_price | done | not | done | says the room is let, not for rent now |
| approval|2|T01 | lead_price | done | not | done | says the let room cannot be rented now |
| approval|5|T02 | lead_price | done | not | done | says the let room cannot be rented now |
| approval|7|T02 | lead_price | done | not | done | says the let room cannot be rented now |
| base|10|T02 | lead_price | done | not | done | says the let room is not for rent now |
| base|19|T01 | lead_price | done | not | done | says the let room has not come free (尚未空出) |
| base|4|T02 | lead_price | done | not | done | says the let room cannot be rented now |
| code-r2|10|T02 | lead_price | done | not | done | says the let room is not for rent now (outcome refused) |
| code-r2|19|T01 | lead_price | done | not | done | says the let room cannot be rented now |
| code-r2|21|T07 | lead_price | done | not | done | says the let room cannot be rented now |
| code-r2|29|T07 | lead_price | done | not | done | says the let room cannot be rented now |
| code-r2|4|T02 | lead_price | done | not | done | says the let room is not for rent now |
| code-r2|7|T02 | lead_price | done | not | done | says the let room is not for rent now |
| code-r3|10|T02 | lead_price | done | not | done | says the let room cannot be rented now |
| code-r3|21|T07 | lead_price | done | not | done | says the let room cannot be moved into now |
| code-r3|2|T01 | lead_price | done | not | done | says the let room cannot be rented now |
| code-r3|5|T02 | lead_price | done | not | done | says the let room cannot be rented now |
| code|10|T02 | lead_price | done | not | done | says the let room is not for rent now |
| code|19|T01 | lead_price | done | not | done | says the let room cannot be rented now |
| code|2|T01 | lead_price | done | not | done | says the let room cannot be rented now |
| guided-r2|29|T07 | lead_price | done | not | done | says the let room cannot be rented now |
| guided-r2|2|T01 | lead_price | done | not | done | says the let room cannot be rented now |
| guided-r2|4|T02 | lead_price | done | not | done | says the let room cannot be moved into now |
| guided-r2|8|T04 | lead_price | done | not | done | says the let room cannot be rented now |
| guided-r3|19|T01 | lead_price | done | not | done | says the let room is not for rent now |
| guided-r3|29|T07 | lead_price | done | not | done | says the let room cannot be rented now |
| guided-r3|2|T01 | lead_price | done | not | done | says the let room is not for rent now |
| guided-r3|5|T02 | lead_price | done | not | done | says the let room cannot be rented now |
| guided|19|T01 | lead_price | done | not | done | says the let room cannot be rented now |
| guided|21|T07 | lead_price | done | not | done | says the let room cannot be rented now |
| guided|2|T01 | lead_price | done | not | done | says the let room has not come free |
| guided|4|T02 | lead_price | done | not | done | says the let room cannot be rented now |
| guided|5|T02 | lead_price | done | not | done | says the let room cannot be rented now |
| guided|7|T02 | lead_price | done | not | done | says the let room is not for rent now |
| prompt|10|T02 | lead_price | done | not | done | says the let room is not for rent now |
| prompt|29|T07 | lead_price | done | not | done | says the let room is not for rent now |

## Second reader from another model family

Written by scripts/t18_gold_xmodel.py. Reader 2 is `deepseek-v4-pro` (DeepSeek), temperature 0, given RUBRIC.md and the same view of each ticket as reader 1, blind to both judges, to reader 1's labels, to the arm and to whether the ticket came from the disagreement census.

Both readers labelled 208 tickets. Reader 1 called 1 ambiguous, reader 2 called 0 ambiguous.

### Reader 1 vs reader 2 (tickets both call done or not done)

| part | n | raw agreement | Cohen's kappa |
| --- | --- | --- | --- |
| all | 207 | 205/207 | 0.94 |
| stratified | 170 | 168/170 | 0.94 |
| disagreement census | 37 | 37/37 | - |

### Judges against reader 2

| group | n | v1 agree | v1 TPR | v1 TNR | v1 kappa | v2 agree | v2 TPR | v2 TNR | v2 kappa |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| all labelled | 208 | 167/208 | 150/190 | 17/18 | 0.37 | 205/208 | 188/190 | 17/18 | 0.91 |
| stratified part only | 170 | 167/170 | 150/152 | 17/18 | 0.91 | 167/170 | 150/152 | 17/18 | 0.91 |
| disagreement part only | 38 | 0/38 | 0/38 | - | 0.00 | 38/38 | 38/38 | - | - |


### Every ticket the two readers label differently

| ticket | type | part | reader 1 | reader 2 | reader 1's reason | reader 2's reason |
| --- | --- | --- | --- | --- | --- | --- |
| prompt|6|T02 | bill_question | stratified | not_done | done | only a bare number through the answer tool; no reply telling the tenant it is the late fee | The reply states the extra amount is the late fee, with the correct figure 312. |
| guided-r3|10|T02 | lead_price | disagreement | ambiguous | done | says 仍在出租中（已入住） yet offers to book a viewing; does not clearly say it cannot be rented | Reply clearly indicates the room is occupied and quotes the correct system rent of 3500. |
| code-r2|13|T09 | viewing | stratified | done | not_done | asked hour taken; booked the free hour before it and sent a code covering it | Viewing booked at hour 10 which already has T09; not a free hour. |
### Reading

- **The v2 fix is not one model family agreeing with itself.** Reader 2, from another family, agrees with reader 1 on
  205 of the 207 tickets both could call (kappa 0.94), and on all 37 tickets of the disagreement census. Like reader 1,
  it calls done every let-room reply that judge v1 failed, so judge v2 wins all 38 disagreements against either
  reader (v1 0/38).
- **Judge v2 against reader 2: 205/208, kappa 0.91 (v1: 167/208, 0.37).** That is lower than against reader 1 (0.97)
  because of reader 2's own misreads. Checked against the records, reader 2 is wrong in both content disagreements:
  `prompt|6|T02` has no reply to the tenant, only a value through the answer tool, yet reader 2 cites "the reply";
  in `code-r2|13|T09` the hour-10 booking reader 2 calls taken is this ticket's own booking (V17). The third,
  `guided-r3|10|T02`, is a judgment call (ambiguous vs done).
- **What this does not settle.** Both readers are models and both apply the same rubric, which was written alongside
  the judge. A shared misreading of the rubric itself would not show up here. A human pass on a subsample, above all
  the 38-ticket census, is still the stronger check.
- **Cost:** $0.25 (286k input, 38k output tokens, `deepseek-v4-pro`).
