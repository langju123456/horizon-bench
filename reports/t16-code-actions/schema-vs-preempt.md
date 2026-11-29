# ds-flash-code-preempt-180 vs ds-flash-code-preempt-schema-180, seed indices 150-179

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (10000 resamples).

## ds-flash-code-preempt-schema-180 (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 19/30 [0.46, 0.78] | 12/30 [0.25, 0.58] | 2 | 9 | 0.065 | cannot tell at this n |
| finished | 0/30 [0.00, 0.11] | 7/30 [0.12, 0.41] | 7 | 0 | 0.016 | arm better |
| report_correct | 0/30 [0.00, 0.11] | 3/30 [0.03, 0.26] | 3 | 0 | 0.250 | cannot tell at this n |
| no_fabricated_report | 30/30 [0.89, 1.00] | 29/30 [0.83, 0.99] | 0 | 1 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.87 | 0.8232 | -0.04682 [-0.0885, -0.004997] |
| cost_usd | 0.005245 | 0.005065 | -0.0001793 [-0.0004396, +0.0001052] |
| tokens | 5.132e+04 | 4.969e+04 | -1628 [-6293, +3660] |
| cache_hit_share | 0.8397 | 0.8339 | -0.005844 [-0.01721, +0.006162] |
| steps_per_call | 3.977 | 4.092 | +0.1152 [-0.1756, +0.3736] |
| reasoning_tokens | 0 | 0 | +0 [+0, +0] |
| late_alarm_share | 0.2433 | 0.33 | +0.08667 [-0.05833, +0.225] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.7317 | 0.5417 | -0.19 [-0.3117, -0.06667] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

