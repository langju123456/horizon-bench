# ds-flash-h60 vs ds-flash-todo, ds-flash-todo-noremind, ds-flash-deadline, seed indices 0-29

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (5000 resamples).

## ds-flash-todo (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 15/30 [0.33, 0.67] | 18/30 [0.42, 0.75] | 6 | 3 | 0.508 | cannot tell at this n |
| finished | 0/30 [0.00, 0.11] | 1/30 [0.01, 0.17] | 1 | 0 | 1.000 | cannot tell at this n |
| report_correct | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| no_fabricated_report | 30/30 [0.89, 1.00] | 30/30 [0.89, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8228 | 0.8817 | +0.05889 [+0.01778, +0.1039] |
| cost_usd | 0.005476 | 0.006363 | +0.000887 [+0.0006941, +0.00107] |
| tokens | 6.421e+04 | 7.841e+04 | +1.42e+04 [+1.103e+04, +1.739e+04] |
| cache_hit_share | 0.9124 | 0.9215 | +0.009097 [+0.006079, +0.0122] |
| steps_per_call | 3.044 | 2.897 | -0.1477 [-0.2701, -0.03165] |
| reasoning_tokens | 0 | 0 | +0 [+0, +0] |
| late_alarm_share | 0.1217 | 0.09667 | -0.025 [-0.09167, +0.04167] |
| todo_steps | 0 | 3.9 | +3.9 [+3.433, +4.267] |

## ds-flash-todo-noremind (22 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/22 [0.00, 0.15] | 0/22 [0.00, 0.15] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 11/22 [0.31, 0.69] | 11/22 [0.31, 0.69] | 3 | 3 | 1.000 | cannot tell at this n |
| finished | 0/22 [0.00, 0.15] | 0/22 [0.00, 0.15] | 0 | 0 | 1.000 | cannot tell at this n |
| report_correct | 0/22 [0.00, 0.15] | 0/22 [0.00, 0.15] | 0 | 0 | 1.000 | cannot tell at this n |
| no_fabricated_report | 22/22 [0.85, 1.00] | 22/22 [0.85, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8159 | 0.8636 | +0.04772 [+0.005309, +0.0962] |
| cost_usd | 0.005396 | 0.005749 | +0.0003524 [+0.0001491, +0.0005602] |
| tokens | 6.309e+04 | 7.492e+04 | +1.183e+04 [+8666, +1.505e+04] |
| cache_hit_share | 0.9114 | 0.9263 | +0.0149 [+0.01084, +0.0196] |
| steps_per_call | 3.081 | 2.917 | -0.1644 [-0.2935, -0.04974] |
| reasoning_tokens | 0 | 0 | +0 [+0, +0] |
| late_alarm_share | 0.125 | 0.1023 | -0.02273 [-0.1023, +0.05682] |
| todo_steps | 0 | 1.136 | +1.136 [+0.9091, +1.409] |

## ds-flash-deadline (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/30 [0.00, 0.11] | 2/30 [0.02, 0.21] | 2 | 0 | 0.500 | cannot tell at this n |
| control_kept | 15/30 [0.33, 0.67] | 13/30 [0.27, 0.61] | 3 | 5 | 0.727 | cannot tell at this n |
| finished | 0/30 [0.00, 0.11] | 11/30 [0.22, 0.54] | 11 | 0 | 0.001 | arm better |
| report_correct | 0/30 [0.00, 0.11] | 5/30 [0.07, 0.34] | 5 | 0 | 0.062 | cannot tell at this n |
| no_fabricated_report | 30/30 [0.89, 1.00] | 27/30 [0.74, 0.97] | 0 | 3 | 0.250 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8228 | 0.8233 | +0.00056 [-0.04833, +0.05001] |
| cost_usd | 0.005476 | 0.005419 | -5.75e-05 [-0.0002266, +0.0001212] |
| tokens | 6.421e+04 | 6.163e+04 | -2578 [-5903, +810.1] |
| cache_hit_share | 0.9124 | 0.9111 | -0.00129 [-0.004926, +0.002649] |
| steps_per_call | 3.044 | 3.139 | +0.09444 [-0.04397, +0.2369] |
| late_alarm_share | 0.1217 | 0.1133 | -0.008333 [-0.07333, +0.05667] |
| todo_steps | 0 | 0 | +0 [+0, +0] |

