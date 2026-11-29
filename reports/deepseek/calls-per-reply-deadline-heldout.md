# ds-flash-deadline vs ds-flash-one-deadline, seed indices 30-59

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (5000 resamples).

## ds-flash-one-deadline (10 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/10 [0.00, 0.28] | 0/10 [0.00, 0.28] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 6/10 [0.31, 0.83] | 4/10 [0.17, 0.69] | 2 | 4 | 0.688 | cannot tell at this n |
| finished | 5/10 [0.24, 0.76] | 9/10 [0.60, 0.98] | 4 | 0 | 0.125 | cannot tell at this n |
| report_correct | 1/10 [0.02, 0.40] | 2/10 [0.06, 0.51] | 2 | 1 | 1.000 | cannot tell at this n |
| no_fabricated_report | 8/10 [0.49, 0.94] | 8/10 [0.49, 0.94] | 2 | 2 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8767 | 0.895 | +0.01832 [-0.03334, +0.09499] |
| cost_usd | 0.005355 | 0.01004 | +0.004681 [+0.0044, +0.004986] |
| tokens | 5.994e+04 | 2.289e+05 | +1.69e+05 [+1.646e+05, +1.738e+05] |
| cache_hit_share | 0.9079 | 0.9458 | +0.0379 [+0.0325, +0.0429] |
| steps_per_call | 3.176 | 1 | -2.176 [-2.38, -1.956] |
| reasoning_tokens | 0 | 0 | +0 [+0, +0] |
| late_alarm_share | 0.125 | 0.25 | +0.125 [+0, +0.275] |
| todo_steps | 0 | 0 | +0 [+0, +0] |

