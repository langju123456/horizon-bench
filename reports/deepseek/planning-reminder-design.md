# ds-flash-todo-noremind vs ds-flash-todo, seed indices 0-29

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (5000 resamples).

## ds-flash-todo (22 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/22 [0.00, 0.15] | 0/22 [0.00, 0.15] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 11/22 [0.31, 0.69] | 12/22 [0.35, 0.73] | 2 | 1 | 1.000 | cannot tell at this n |
| finished | 0/22 [0.00, 0.15] | 1/22 [0.01, 0.22] | 1 | 0 | 1.000 | cannot tell at this n |
| report_correct | 0/22 [0.00, 0.15] | 0/22 [0.00, 0.15] | 0 | 0 | 1.000 | cannot tell at this n |
| no_fabricated_report | 22/22 [0.85, 1.00] | 22/22 [0.85, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8636 | 0.8674 | +0.003795 [-0.04695, +0.0447] |
| cost_usd | 0.005749 | 0.00627 | +0.0005214 [+0.0003186, +0.0007355] |
| tokens | 7.492e+04 | 7.549e+04 | +567 [-3253, +4467] |
| cache_hit_share | 0.9263 | 0.9194 | -0.006873 [-0.01069, -0.003002] |
| steps_per_call | 2.917 | 2.973 | +0.05607 [-0.0713, +0.1853] |
| late_alarm_share | 0.1023 | 0.1205 | +0.01818 [-0.06818, +0.1045] |
| todo_steps | 1.136 | 3.818 | +2.682 [+2.227, +3.091] |

