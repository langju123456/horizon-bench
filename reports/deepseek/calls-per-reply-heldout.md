# ds-flash-h60 vs ds-flash-one, ds-flash-one-deadline, seed indices 30-59

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (5000 resamples).

## ds-flash-one (22 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/22 [0.00, 0.15] | 0/22 [0.00, 0.15] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 7/22 [0.16, 0.53] | 4/22 [0.07, 0.39] | 2 | 5 | 0.453 | cannot tell at this n |
| finished | 0/22 [0.00, 0.15] | 1/22 [0.01, 0.22] | 1 | 0 | 1.000 | cannot tell at this n |
| report_correct | 0/22 [0.00, 0.15] | 0/22 [0.00, 0.15] | 0 | 0 | 1.000 | cannot tell at this n |
| no_fabricated_report | 22/22 [0.85, 1.00] | 21/22 [0.78, 0.99] | 0 | 1 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8144 | 0.8227 | +0.008332 [-0.06515, +0.0826] |
| cost_usd | 0.005638 | 0.009973 | +0.004335 [+0.004155, +0.004516] |
| tokens | 6.91e+04 | 2.307e+05 | +1.616e+05 [+1.582e+05, +1.653e+05] |
| cache_hit_share | 0.9183 | 0.9454 | +0.02711 [+0.0243, +0.03017] |
| steps_per_call | 2.863 | 1 | -1.863 [-1.973, -1.755] |
| late_alarm_share | 0.1295 | 0.3409 | +0.2114 [+0.1182, +0.3068] |
| todo_steps | 0 | 0 | +0 [+0, +0] |

## ds-flash-one-deadline (22 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/22 [0.00, 0.15] | 0/22 [0.00, 0.15] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 7/22 [0.16, 0.53] | 6/22 [0.13, 0.48] | 3 | 4 | 1.000 | cannot tell at this n |
| finished | 0/22 [0.00, 0.15] | 21/22 [0.78, 0.99] | 21 | 0 | 0.000 | arm better |
| report_correct | 0/22 [0.00, 0.15] | 8/22 [0.20, 0.57] | 8 | 0 | 0.008 | arm better |
| no_fabricated_report | 22/22 [0.85, 1.00] | 17/22 [0.57, 0.90] | 0 | 5 | 0.062 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8144 | 0.8576 | +0.04319 [-0.01214, +0.1008] |
| cost_usd | 0.005638 | 0.01001 | +0.004372 [+0.004194, +0.004543] |
| tokens | 6.91e+04 | 2.286e+05 | +1.595e+05 [+1.561e+05, +1.63e+05] |
| cache_hit_share | 0.9183 | 0.9461 | +0.02772 [+0.02498, +0.03074] |
| steps_per_call | 2.863 | 1 | -1.863 [-1.973, -1.755] |
| reasoning_tokens | 0 | 0 | +0 [+0, +0] |
| late_alarm_share | 0.1295 | 0.3295 | +0.2 [+0.08182, +0.3295] |
| todo_steps | 0 | 0 | +0 [+0, +0] |

