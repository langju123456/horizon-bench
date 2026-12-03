# ds-mem3-pro-complete-one vs dsa-mem-pro-force, seed indices 210-239

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (10000 resamples).

## dsa-mem-pro-force (1 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/1 [0.00, 0.79] | 0/1 [0.00, 0.79] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 1/1 [0.21, 1.00] | 0/1 [0.00, 0.79] | 0 | 1 | 1.000 | cannot tell at this n |
| finished | 1/1 [0.21, 1.00] | 1/1 [0.21, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |
| report_correct | 1/1 [0.21, 1.00] | 1/1 [0.21, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |
| no_fabricated_report | 1/1 [0.21, 1.00] | 1/1 [0.21, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 1 | 0.95 | -0.05 [-0.05, -0.05] |
| cost_usd | 0.0399 | 0.04243 | +0.002529 [+0.002529, +0.002529] |
| tokens | 2.537e+05 | 2.447e+05 | -8999 [-8999, -8999] |
| cache_hit_share | 0.9599 | 0.9444 | -0.01551 [-0.01551, -0.01551] |
| steps_per_call | 1 | 1 | +0 [+0, +0] |
| late_alarm_share | 1 | 1 | +0 [+0, +0] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 1 | 0.85 | -0.15 [-0.15, -0.15] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

