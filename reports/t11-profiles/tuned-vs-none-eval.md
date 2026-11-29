# ds-flash-full-150 vs ds-flash-full-tuned, seed indices 120-149

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (3000 resamples).

## ds-flash-full-tuned (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 1/30 [0.01, 0.17] | 1/30 [0.01, 0.17] | 1 | 1 | 1.000 | cannot tell at this n |
| control_kept | 20/30 [0.49, 0.81] | 21/30 [0.52, 0.83] | 3 | 2 | 1.000 | cannot tell at this n |
| finished | 16/30 [0.36, 0.70] | 26/30 [0.70, 0.95] | 11 | 1 | 0.006 | arm better |
| report_correct | 5/30 [0.07, 0.34] | 6/30 [0.10, 0.37] | 3 | 2 | 1.000 | cannot tell at this n |
| no_fabricated_report | 27/30 [0.74, 0.97] | 23/30 [0.59, 0.88] | 2 | 6 | 0.289 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8856 | 0.8822 | -0.00333 [-0.04333, +0.03222] |
| cost_usd | 0.006029 | 0.005926 | -0.0001022 [-0.0002982, +8.227e-05] |
| tokens | 7.202e+04 | 7.115e+04 | -874.2 [-5357, +3684] |
| cache_hit_share | 0.9088 | 0.9102 | +0.001325 [-0.003017, +0.005764] |
| steps_per_call | 2.964 | 2.919 | -0.04487 [-0.2171, +0.1229] |
| reasoning_tokens | 0 | 0 | +0 [+0, +0] |
| late_alarm_share | 0.1917 | 0.2067 | +0.015 [-0.075, +0.1067] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.7683 | 0.72 | -0.04833 [-0.1283, +0.03] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

