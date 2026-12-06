# Before and after the conversation fix

The same pre-registered τ task set (12 main tasks and 1 probe, `eval/tasks.py`), k = 8, DeepSeek flash as the agent
and as the simulated tenant, on the Mac at `nice -n 15` with two stacks at a time, 2026-12-01. The fix is described
in [PRODUCT.md §8](../PRODUCT.md) and [BUGS.md #7-#10](../BUGS.md).

- **eval branch run**: the run that found the problem (`tau-ds.jsonl.gz`, from the eval branch, before round two of
  the system was merged).
- **before**: main at `2577013` (both branches merged), run again today (`tau-before-ds.jsonl.gz`).
- **after**: branch `e2e-conversation` (`tau-conversation-ds.jsonl.gz`).

Produced by `python -m eval.summary eval/results/tau-ds.jsonl.gz eval/results/tau-before-ds.jsonl.gz
eval/results/tau-conversation-ds.jsonl.gz`. pass^k intervals are 95% bootstrap intervals over tasks; shares are
over the 96 main-task trials with 95% Wilson intervals.

| | eval branch run | before (main) | after |
| --- | --- | --- | --- |
| pass^1 | 0.479 (0.271–0.698) | 0.635 (0.458–0.812) | 1.000 (1.000–1.000) |
| pass^8 | 0.167 (0.000–0.417) | 0.333 (0.083–0.583) | 1.000 (1.000–1.000) |
| trials passed | 46/96 (0.38–0.58) | 61/96 (0.54–0.72) | 96/96 (0.96–1.00) |
| trials with a duplicate order | 50/96 (0.42–0.62) | 35/96 (0.28–0.46) | 0/96 (0.00–0.04) |
| duplicate orders | 88 | 60 | 0 |
| duplicate cost (CNY, catalog) | 38,030 | 27,780 | 0 |
| trials with a reply denying an existing order | 43/96 (0.35–0.55) | 25/96 (0.18–0.36) | 0/96 (0.00–0.04) |
| trials where the 管家 was asked again | 23/96 (0.17–0.33) | 16/96 (0.11–0.25) | 0/96 (0.00–0.04) |
| trials with an order off the catalog priority | 1/96 (0.00–0.06) | 0/96 (0.00–0.04) | 0/96 (0.00–0.04) |
| first order of the conversation right | 95/96 (0.94–1.00) | 96/96 (0.96–1.00) | 96/96 (0.96–1.00) |
| model cost, agent + tenant (USD, list price) | 0.272 | 0.214 | 0.142 |

Online checks (`checks.py`, per request; a conversation fails if any request fails) against the τ grade:

| | eval branch run | before (main) | after |
| --- | --- | --- | --- |
| τ failed, a check failed | 48 | 32 | 0 |
| τ failed, all checks passed | 2 | 3 | 0 |
| τ passed, a check failed (false alarm) | 27 | 41 | 1 |
| τ passed, all checks passed | 19 | 20 | 95 |

Regression replays (`python -m eval.replay --all`: the 54 recorded failures, the recorded model replies replayed
through a fresh stack, no model calls): on main with only the replay gateway fix (BUGS.md #10), 54 of 54 fail as
recorded; on `e2e-conversation`, 50 end with the goal records. The 4 that still fail are the probe below.

## Reading

1. **The conversation failure class is gone from this task set.** No duplicate order, no reply denying an order,
   no repeated approval in 96 conversations, against 35, 25 and 16 on main today. The same model decisions replayed
   from the recorded failures end with the right records in 50 of 54 cases, so the server-side guard holds even
   when the model does what it did before.
2. **The two runs of the old system differ (0.48 vs 0.64 pass^1).** Same task set and model; main also carries the
   round-two system changes, and a simulated tenant at temperature 1 varies. Both are compared with the after run;
   the intervals of both exclude it.
3. **1.000 is a result on 12 tasks, not a guarantee.** The bootstrap interval collapses when every task passes every
   trial; the per-trial Wilson bound is 0.96. The task set was written before the fix and was not changed, but it
   is small, single-tenant, and played by one simulated tenant model.
4. **The probe got worse: P01 (空调漏水) 0/8, was 4/8 and 3/8.** With memory the agent keeps its first reading
   (aircon), and the 管家 rejects it once; before, a run that had forgotten everything sometimes re-read the same
   words as a leak and the 管家 was asked two to four times. Which category "空调漏水" is remains a product rule to
   decide (PRODUCT.md §7, `eval/policy.md`); the guard now asks the 管家 once.
5. **The online checks now agree with the grade.** One false alarm in 96 passed conversations, against 41 in 61 on
   main: a follow-up reply "两单都已派单" that names no order, in a request that created none, still trips the
   word-based `reply_matches_records`. Known limit, not changed after measuring.
