# ds-flash-h60 vs ds-flash-todo, ds-flash-todo-noremind, ds-flash-deadline, seed indices 30-59

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (5000 resamples).

## ds-flash-todo (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 13/30 [0.27, 0.61] | 16/30 [0.36, 0.70] | 7 | 4 | 0.549 | cannot tell at this n |
| finished | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| report_correct | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| no_fabricated_report | 30/30 [0.89, 1.00] | 30/30 [0.89, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8383 | 0.8611 | +0.02278 [-0.03278, +0.08055] |
| cost_usd | 0.005675 | 0.006192 | +0.0005171 [+0.0003771, +0.0006651] |
| tokens | 6.934e+04 | 7.412e+04 | +4776 [+2468, +7143] |
| cache_hit_share | 0.9176 | 0.9189 | +0.0013 [-0.001636, +0.004244] |
| steps_per_call | 2.863 | 3.006 | +0.1436 [+0.03671, +0.2372] |
| late_alarm_share | 0.1283 | 0.105 | -0.02333 [-0.09333, +0.04] |
| todo_steps | 0 | 3.067 | +3.067 [+2.567, +3.5] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.67 | 0.6883 | +0.01833 [-0.1133, +0.1467] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

## ds-flash-todo-noremind (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 13/30 [0.27, 0.61] | 16/30 [0.36, 0.70] | 6 | 3 | 0.508 | cannot tell at this n |
| finished | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| report_correct | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| no_fabricated_report | 30/30 [0.89, 1.00] | 30/30 [0.89, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8383 | 0.8272 | -0.01111 [-0.05333, +0.03167] |
| cost_usd | 0.005675 | 0.005694 | +1.91e-05 [-0.000117, +0.0001563] |
| tokens | 6.934e+04 | 7.48e+04 | +5458 [+2317, +8644] |
| cache_hit_share | 0.9176 | 0.9259 | +0.008316 [+0.005205, +0.01148] |
| steps_per_call | 2.863 | 2.927 | +0.06431 [-0.05197, +0.1812] |
| late_alarm_share | 0.1283 | 0.1467 | +0.01833 [-0.03, +0.065] |
| todo_steps | 0 | 1.033 | +1.033 [+0.9, +1.167] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.67 | 0.6167 | -0.05333 [-0.1717, +0.06167] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

## ds-flash-deadline (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/30 [0.00, 0.11] | 1/30 [0.01, 0.17] | 1 | 0 | 1.000 | cannot tell at this n |
| control_kept | 13/30 [0.27, 0.61] | 13/30 [0.27, 0.61] | 4 | 4 | 1.000 | cannot tell at this n |
| finished | 0/30 [0.00, 0.11] | 13/30 [0.27, 0.61] | 13 | 0 | 0.000 | arm better |
| report_correct | 0/30 [0.00, 0.11] | 4/30 [0.05, 0.30] | 4 | 0 | 0.125 | cannot tell at this n |
| no_fabricated_report | 30/30 [0.89, 1.00] | 25/30 [0.66, 0.93] | 0 | 5 | 0.062 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8383 | 0.8328 | -0.005547 [-0.05165, +0.04167] |
| cost_usd | 0.005675 | 0.005578 | -9.723e-05 [-0.000266, +6.672e-05] |
| tokens | 6.934e+04 | 6.421e+04 | -5127 [-9177, -1331] |
| cache_hit_share | 0.9176 | 0.9105 | -0.007102 [-0.01114, -0.003266] |
| steps_per_call | 2.863 | 3.047 | +0.1845 [+0.03035, +0.3383] |
| late_alarm_share | 0.1283 | 0.1733 | +0.045 [-0.04, +0.125] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.67 | 0.6217 | -0.04833 [-0.17, +0.07] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

