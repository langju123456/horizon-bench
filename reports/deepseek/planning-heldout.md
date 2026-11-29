# ds-flash-h60 vs ds-flash-todo, ds-flash-todo-noremind, ds-flash-deadline, seed indices 30-59

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (5000 resamples).

## ds-flash-todo (26 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/26 [0.00, 0.13] | 0/26 [0.00, 0.13] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 11/26 [0.26, 0.61] | 13/26 [0.32, 0.68] | 6 | 4 | 0.754 | cannot tell at this n |
| finished | 0/26 [0.00, 0.13] | 0/26 [0.00, 0.13] | 0 | 0 | 1.000 | cannot tell at this n |
| report_correct | 0/26 [0.00, 0.13] | 0/26 [0.00, 0.13] | 0 | 0 | 1.000 | cannot tell at this n |
| no_fabricated_report | 26/26 [0.87, 1.00] | 26/26 [0.87, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8314 | 0.8609 | +0.02949 [-0.03269, +0.09295] |
| cost_usd | 0.005629 | 0.006159 | +0.0005302 [+0.0003682, +0.0006859] |
| tokens | 6.839e+04 | 7.305e+04 | +4655 [+2226, +7067] |
| cache_hit_share | 0.9173 | 0.9176 | +0.000293 [-0.002582, +0.003218] |
| steps_per_call | 2.892 | 3.033 | +0.141 [+0.0314, +0.2448] |
| late_alarm_share | 0.1192 | 0.09231 | -0.02692 [-0.1, +0.04615] |
| todo_steps | 0 | 2.962 | +2.962 [+2.423, +3.462] |

## ds-flash-todo-noremind

No run matches the base batch on policy, tools, horizon and seed.

## ds-flash-deadline (26 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/26 [0.00, 0.13] | 1/26 [0.01, 0.19] | 1 | 0 | 1.000 | cannot tell at this n |
| control_kept | 11/26 [0.26, 0.61] | 12/26 [0.29, 0.65] | 4 | 3 | 1.000 | cannot tell at this n |
| finished | 0/26 [0.00, 0.13] | 12/26 [0.29, 0.65] | 12 | 0 | 0.000 | arm better |
| report_correct | 0/26 [0.00, 0.13] | 3/26 [0.04, 0.29] | 3 | 0 | 0.250 | cannot tell at this n |
| no_fabricated_report | 26/26 [0.87, 1.00] | 21/26 [0.62, 0.91] | 0 | 5 | 0.062 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8314 | 0.8378 | +0.006419 [-0.0423, +0.05516] |
| cost_usd | 0.005629 | 0.005509 | -0.0001198 [-0.0002974, +6.77e-05] |
| tokens | 6.839e+04 | 6.217e+04 | -6226 [-1.055e+04, -2039] |
| cache_hit_share | 0.9173 | 0.9089 | -0.00845 [-0.01303, -0.004148] |
| steps_per_call | 2.892 | 3.116 | +0.2239 [+0.0517, +0.396] |
| late_alarm_share | 0.1192 | 0.1615 | +0.04231 [-0.04808, +0.125] |
| todo_steps | 0 | 0 | +0 [+0, +0] |

