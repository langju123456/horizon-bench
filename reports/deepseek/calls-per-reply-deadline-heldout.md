# ds-flash-deadline vs ds-flash-one-deadline, seed indices 30-59

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (5000 resamples).

## ds-flash-one-deadline (22 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/22 [0.00, 0.15] | 0/22 [0.00, 0.15] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 9/22 [0.23, 0.61] | 6/22 [0.13, 0.48] | 2 | 5 | 0.453 | cannot tell at this n |
| finished | 8/22 [0.20, 0.57] | 21/22 [0.78, 0.99] | 13 | 0 | 0.000 | arm better |
| report_correct | 2/22 [0.03, 0.28] | 8/22 [0.20, 0.57] | 7 | 1 | 0.070 | cannot tell at this n |
| no_fabricated_report | 18/22 [0.61, 0.93] | 17/22 [0.57, 0.90] | 3 | 4 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8235 | 0.8576 | +0.03409 [-0.01212, +0.08106] |
| cost_usd | 0.005505 | 0.01001 | +0.004505 [+0.004277, +0.004744] |
| tokens | 6.174e+04 | 2.286e+05 | +1.669e+05 [+1.624e+05, +1.714e+05] |
| cache_hit_share | 0.9081 | 0.9461 | +0.03798 [+0.03371, +0.04257] |
| steps_per_call | 3.154 | 1 | -2.154 [-2.334, -1.981] |
| reasoning_tokens | 0 | 0 | +0 [+0, +0] |
| late_alarm_share | 0.1682 | 0.3295 | +0.1614 [+0.025, +0.3091] |
| todo_steps | 0 | 0 | +0 [+0, +0] |

