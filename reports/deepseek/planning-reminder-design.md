# ds-flash-todo-noremind vs ds-flash-todo, seed indices 0-29

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (5000 resamples).

## ds-flash-todo (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 17/30 [0.39, 0.73] | 18/30 [0.42, 0.75] | 2 | 1 | 1.000 | cannot tell at this n |
| finished | 0/30 [0.00, 0.11] | 1/30 [0.01, 0.17] | 1 | 0 | 1.000 | cannot tell at this n |
| report_correct | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| no_fabricated_report | 30/30 [0.89, 1.00] | 30/30 [0.89, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8744 | 0.8817 | +0.007227 [-0.02944, +0.03944] |
| cost_usd | 0.005776 | 0.006363 | +0.0005869 [+0.0003937, +0.0007862] |
| tokens | 7.638e+04 | 7.841e+04 | +2030 [-1710, +6064] |
| cache_hit_share | 0.9268 | 0.9215 | -0.005306 [-0.008566, -0.00208] |
| steps_per_call | 2.867 | 2.897 | +0.02945 [-0.08271, +0.1404] |
| late_alarm_share | 0.075 | 0.09667 | +0.02167 [-0.04833, +0.08671] |
| todo_steps | 1.2 | 3.9 | +2.7 [+2.267, +3.1] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.6867 | 0.6983 | +0.01167 [-0.08167, +0.095] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

