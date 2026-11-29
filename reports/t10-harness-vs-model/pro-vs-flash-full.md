# ds-flash-full vs ds-pro-full

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (5000 resamples).

## ds-pro-full (10 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/10 [0.00, 0.28] | 0/10 [0.00, 0.28] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 8/10 [0.49, 0.94] | 6/10 [0.31, 0.83] | 1 | 3 | 0.625 | cannot tell at this n |
| finished | 2/10 [0.06, 0.51] | 3/10 [0.11, 0.60] | 2 | 1 | 1.000 | cannot tell at this n |
| report_correct | 0/10 [0.00, 0.28] | 1/10 [0.02, 0.40] | 1 | 0 | 1.000 | cannot tell at this n |
| no_fabricated_report | 10/10 [0.72, 1.00] | 10/10 [0.72, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.935 | 0.8867 | -0.04832 [-0.135, +0.01001] |
| cost_usd | 0.005776 | 0.02156 | +0.01579 [+0.01479, +0.01683] |
| tokens | 6.969e+04 | 6.571e+04 | -3980 [-8016, +279.4] |
| cache_hit_share | 0.9083 | 0.911 | +0.002689 [-0.002458, +0.008572] |
| steps_per_call | 3.006 | 3.12 | +0.114 [-0.01449, +0.2326] |
| late_alarm_share | 0.2 | 0.5 | +0.3 [+0.15, +0.475] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 0.2 | -0.8 [-1, -0.5] |
| band_after_reset | 0.805 | 0.685 | -0.12 [-0.33, +0.03] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

