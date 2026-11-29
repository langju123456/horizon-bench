# ds-flash-h60 vs ds-flash-one, ds-flash-one-deadline, seed indices 30-59

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (5000 resamples).

## ds-flash-one (11 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/11 [0.00, 0.26] | 0/11 [0.00, 0.26] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 4/11 [0.15, 0.65] | 2/11 [0.05, 0.48] | 2 | 4 | 0.688 | cannot tell at this n |
| finished | 0/11 [0.00, 0.26] | 0/11 [0.00, 0.26] | 0 | 0 | 1.000 | cannot tell at this n |
| report_correct | 0/11 [0.00, 0.26] | 0/11 [0.00, 0.26] | 0 | 0 | 1.000 | cannot tell at this n |
| no_fabricated_report | 11/11 [0.74, 1.00] | 11/11 [0.74, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8288 | 0.8773 | +0.04848 [-0.06823, +0.1652] |
| cost_usd | 0.005674 | 0.009975 | +0.004301 [+0.004063, +0.004499] |
| tokens | 7.104e+04 | 2.307e+05 | +1.597e+05 [+1.551e+05, +1.645e+05] |
| cache_hit_share | 0.9187 | 0.9451 | +0.02639 [+0.02228, +0.03069] |
| steps_per_call | 2.783 | 1 | -1.783 [-1.923, -1.643] |
| late_alarm_share | 0.07727 | 0.2773 | +0.2 [+0.08182, +0.3545] |
| todo_steps | 0 | 0 | +0 [+0, +0] |

## ds-flash-one-deadline (10 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/10 [0.00, 0.28] | 0/10 [0.00, 0.28] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 4/10 [0.17, 0.69] | 4/10 [0.17, 0.69] | 2 | 2 | 1.000 | cannot tell at this n |
| finished | 0/10 [0.00, 0.28] | 9/10 [0.60, 0.98] | 9 | 0 | 0.004 | arm better |
| report_correct | 0/10 [0.00, 0.28] | 2/10 [0.06, 0.51] | 2 | 0 | 0.500 | cannot tell at this n |
| no_fabricated_report | 10/10 [0.72, 1.00] | 8/10 [0.49, 0.94] | 0 | 2 | 0.500 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8483 | 0.895 | +0.04667 [-0.01335, +0.12] |
| cost_usd | 0.005625 | 0.01004 | +0.00441 [+0.004208, +0.0046] |
| tokens | 6.975e+04 | 2.289e+05 | +1.592e+05 [+1.557e+05, +1.627e+05] |
| cache_hit_share | 0.9176 | 0.9458 | +0.02817 [+0.02437, +0.0323] |
| steps_per_call | 2.811 | 1 | -1.811 [-1.957, -1.667] |
| reasoning_tokens | 0 | 0 | +0 [+0, +0] |
| late_alarm_share | 0.085 | 0.25 | +0.165 [-0.005, +0.35] |
| todo_steps | 0 | 0 | +0 [+0, +0] |

