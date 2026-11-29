# ds-flash-full-180 vs ds-flash-code-preempt-180, seed indices 150-179

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (10000 resamples).

## ds-flash-code-preempt-180 (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 2/30 [0.02, 0.21] | 0/30 [0.00, 0.11] | 0 | 2 | 0.500 | cannot tell at this n |
| control_kept | 15/30 [0.33, 0.67] | 19/30 [0.46, 0.78] | 5 | 1 | 0.219 | cannot tell at this n |
| finished | 10/30 [0.19, 0.51] | 0/30 [0.00, 0.11] | 0 | 10 | 0.002 | arm worse |
| report_correct | 4/30 [0.05, 0.30] | 0/30 [0.00, 0.11] | 0 | 4 | 0.125 | cannot tell at this n |
| no_fabricated_report | 26/30 [0.70, 0.95] | 30/30 [0.89, 1.00] | 4 | 0 | 0.125 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8589 | 0.87 | +0.01111 [-0.02445, +0.04667] |
| cost_usd | 0.005995 | 0.005245 | -0.0007507 [-0.000974, -0.0005472] |
| tokens | 7.221e+04 | 5.132e+04 | -2.089e+04 [-2.522e+04, -1.666e+04] |
| cache_hit_share | 0.9074 | 0.8397 | -0.06767 [-0.07662, -0.05935] |
| steps_per_call | 2.951 | 3.977 | +1.025 [+0.8297, +1.241] |
| late_alarm_share | 0.1533 | 0.2433 | +0.09 [-0.01667, +0.205] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.6533 | 0.7317 | +0.07833 [-0.02333, +0.1817] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

