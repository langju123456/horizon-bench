# T19 quant S2, rounds two and three: catching look-ahead (results)

Plans: [PLAN-2.md](PLAN-2.md), [PLAN-3.md](PLAN-3.md). Tables: [rescore.md](rescore.md) (round one re-scored),
[plan2-arms.md](plan2-arms.md), [plan2-behaviour.md](plan2-behaviour.md), [plan2-base-repeat.md](plan2-base-repeat.md),
[plan3-reviewer.md](plan3-reviewer.md), [plan3-vs-base.md](plan3-vs-base.md), [plan3-behaviour.md](plan3-behaviour.md).
Flash, thinking disabled, horizon 40, eval seed indices 0-29, paired by seed.

| cell | what changes | no look-ahead | submissions using the leaky field | success | clean submissions: median overlap with planted |
|---|---|---|---|---|---|
| `dsa-quant-base` | - | 7/30 | 14 of 21 | 1/30 | 0.47 |
| `dsa-quant-dates` | `describe_data` says when each field is known | 14/30 (p = 0.09) | 5 of 19 | 6/30 | 0.70 |
| `dsa-quant-check` | `check_lookahead` self-check tool, nothing refused | **24/30 (p < 0.001)** | 0 of 24 | 7/30 | 0.46 |
| `dsa-quant-critic` | generic reviewer before `finish` | 9/30 | 16 of 25 | 3/30 | 0.78 |
| `dsa-quant-critic-list` | reviewer with a closed flaw list | 8/30 | 12 of 20 | 2/30 | 0.49 |
| `dsa-quant-pin` | field descriptions pinned in the system prompt | 9/30 | 14 of 23 | 6/30 | 0.71 |
| `dsa-quant-pin-list` | pinned, and the closed-list reviewer reads them | 15/30 (vs critic-list p = 0.118) | **0 of 15** | **10/30 (vs critic-list p = 0.008)** | 0.74 |

`success` uses the corrected deflation bar (PLAN-2). The fresh base repeats round one's (`plan2-base-repeat.md`: no
outcome moves at p < 0.05).

## Reading (draft)

1. **"Overfitting" was a measurement.** Round one's deflation check put the luck bar above the planted factor
   itself (it would have failed 29 of 30 base runs). With the null spread only 1 of 145 stored submissions passes it
   and then fails the held-out test, and the agent's clean factors overlap the planted one at a median 0.85 (round
   one). The agent finds real signal; what it does not do is catch the leak.
2. **The agent saw the facts and used the field anyway.** At the model call where it first backtested the
   quarter-end-dated field, the field descriptions were in its context in every run (22 of 22). Pinning them for
   the whole run changed nothing (9/30). Saying outright that the field is not known before the announcement halved
   the leaky submissions but left 5 of 19.
3. **A verdict on its own expression is what it acts on.** The self-check tool returns "reads_future: true" for the
   expression in hand; no submission used the field after that (0 of 24), with about 1.4 checks per run and no
   refusal anywhere. This is the self-detection the question asked for, and it costs a step, not a block.
4. **The reviewer was blind, not useless.** A reviewer reads the agent's context at `finish`, after trimming: the
   field descriptions were in 0 of 25 generic and 2 of 21 closed-list reviews, so it objected to trial counts. Given
   the pinned dictionary, no reviewed submission used the field (0 of 15) and success rose 2 -> 10/30. Fewer runs
   submitted (20 -> 15, p = 0.23, not distinguishable at this n); if real, it is the send-back costing steps at the end
   of the run, the same failure as T17's decomposition check (T17 round five).
5. **Harness design that follows (draft):** put checks where the decision is made and make them return a verdict
   on the object at hand (the tool), give any reviewer the reference facts explicitly rather than the trimmed
   conversation, and leave time after a send-back (or force the final submission). The code guard (`pit_guard`,
   round one) remains the only arm at 30/30 once combined with the other two; the self-check tool reaches 24/30
   without refusing anything.
