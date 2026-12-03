# LLM judge, round two (results)

Plan: [PLAN-2.md](PLAN-2.md). Part 1 (no new call): [round2-free.md](round2-free.md). Part 2: `sa2.json` (Flash
simulated annotators on the entity-sliced views of the 400 test tickets; 927 new calls, $0.18).

## Part 1: combining the jury (cached answers)

| views | Flash alone: kappa / false pass | majority of three: kappa / false pass | Flash stands, weak FAIL escalates: kappa / false pass / escalated |
|---|---|---|---|
| v1 (pre-registered) | 0.82 / 0.04 | 0.78 / 0.08 | 0.82 / 0.03 / 74 of 400 |
| v2 (entity-sliced) | 0.96 / 0.04 | 0.87 / 0.13 | 0.97 / 0.03 / 55 of 400 |

- The majority vote is below Flash on both views, and on the better views its false-pass rate rises to 0.13: the
  two 7-9B judges grow more lenient when they see more evidence, and they outvote Flash.
- Letting a weak judge only escalate (never overturn) keeps Flash's agreement and lowers false passes by one point,
  at the price of sending 14-18 % of tickets to a stronger reviewer. Not worth it against Flash alone here.

## Part 2: the cascade with fixed views and an exchangeable calibration set

The bar, unchanged from round one: guaranteed agreement on decided tickets >= 0.9 (alpha 0.1, delta 0.1), coverage
>= 0.7, false pass <= 0.1. Calibration on a random half of the test set, scored on the other half.

| | threshold found | held-out tickets decided by Flash | errors among them | false passes |
|---|---|---|---|---|
| split 0 (pre-registered) | yes | 186 / 200 (93 %) | 6 (3.2 %) | 1 |
| 50 random splits | 50 / 50 | median 100 %, lowest 91.5 % | median 6 %, highest 8 % | - |

- **The bar is met by Flash alone.** On the pre-registered split Flash decides 93 % of the held-out tickets with
  3.2 % errors; a Flash -> Pro cascade would send Pro about 7 %. Round one's "no ticket decided, no money saved" came
  from the calibration set (37 hand-picked hard cases out of 207, not exchangeable with the test set) and from the
  mis-sliced views, not from the method.
- **The bar was tight at round one's sizes.** With 174 tickets above a threshold the exact bound allows 11 errors;
  Pro had 14 (round2-free.md, section 2).
- **Simulated annotators are less accurate than the jury prompt on the same views.** Flash with three short
  in-context annotators: accuracy 0.95, kappa 0.84 on all 400; Flash with the AgentRewardBench prompt (reasoning,
  then a verdict): 0.99, 0.96. The confidence the cascade needs costs some accuracy.

## Limits

- The v2 views were fixed after reading the round-one disagreements and are scored on the same tickets: exploratory.
- The reference is the code judge; one reader (Claude) checked the disagreements.
- Pro was not re-run on v2 views; the cascade's second stage is estimated from Flash's escalation share only.
