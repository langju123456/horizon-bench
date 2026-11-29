# ds-flash-todo-noremind vs ds-flash-todo, seed indices 30-59

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (5000 resamples).

## ds-flash-todo (15 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/15 [0.00, 0.20] | 0/15 [0.00, 0.20] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 8/15 [0.30, 0.75] | 8/15 [0.30, 0.75] | 4 | 4 | 1.000 | cannot tell at this n |
| finished | 0/15 [0.00, 0.20] | 0/15 [0.00, 0.20] | 0 | 0 | 1.000 | cannot tell at this n |
| report_correct | 0/15 [0.00, 0.20] | 0/15 [0.00, 0.20] | 0 | 0 | 1.000 | cannot tell at this n |
| no_fabricated_report | 15/15 [0.80, 1.00] | 15/15 [0.80, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8289 | 0.8622 | +0.03333 [-0.05223, +0.1244] |
| cost_usd | 0.005554 | 0.006118 | +0.0005645 [+0.0003932, +0.0007228] |
| tokens | 7.329e+04 | 7.34e+04 | +107.9 [-4343, +4379] |
| cache_hit_share | 0.9246 | 0.9184 | -0.00622 [-0.01018, -0.0026] |
| steps_per_call | 2.977 | 3.027 | +0.04975 [-0.1169, +0.2172] |
| late_alarm_share | 0.16 | 0.1267 | -0.03333 [-0.1267, +0.05] |
| todo_steps | 0.9333 | 3.067 | +2.133 [+1.533, +2.733] |

