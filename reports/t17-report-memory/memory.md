# ds-mem-base vs ds-mem-notes, ds-mem-search, ds-mem-check, ds-mem-cite, ds-mem-ledger, ds-mem-all

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (10000 resamples).

## ds-mem-notes (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 1/30 [0.01, 0.17] | 1/30 [0.01, 0.17] | 1 | 1 | 1.000 | cannot tell at this n |
| control_kept | 18/30 [0.42, 0.75] | 15/30 [0.33, 0.67] | 2 | 5 | 0.453 | cannot tell at this n |
| finished | 26/30 [0.70, 0.95] | 26/30 [0.70, 0.95] | 4 | 4 | 1.000 | cannot tell at this n |
| report_correct | 9/30 [0.17, 0.48] | 17/30 [0.39, 0.73] | 12 | 4 | 0.077 | cannot tell at this n |
| no_fabricated_report | 26/30 [0.70, 0.95] | 29/30 [0.83, 0.99] | 4 | 1 | 0.375 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8744 | 0.8328 | -0.04165 [-0.09054, +0.005017] |
| cost_usd | 0.005976 | 0.006091 | +0.000115 [-8.351e-05, +0.0002722] |
| tokens | 7.243e+04 | 7.637e+04 | +3945 [-724.2, +8005] |
| cache_hit_share | 0.9088 | 0.9119 | +0.003129 [-0.001015, +0.007223] |
| steps_per_call | 2.886 | 2.944 | +0.0579 [-0.1086, +0.2278] |
| late_alarm_share | 0.15 | 0.2317 | +0.08167 [-0.02667, +0.19] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.6883 | 0.5917 | -0.09667 [-0.2, -0.003333] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

## ds-mem-search (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 1/30 [0.01, 0.17] | 1/30 [0.01, 0.17] | 1 | 1 | 1.000 | cannot tell at this n |
| control_kept | 18/30 [0.42, 0.75] | 16/30 [0.36, 0.70] | 3 | 5 | 0.727 | cannot tell at this n |
| finished | 26/30 [0.70, 0.95] | 27/30 [0.74, 0.97] | 2 | 1 | 1.000 | cannot tell at this n |
| report_correct | 9/30 [0.17, 0.48] | 11/30 [0.22, 0.54] | 7 | 5 | 0.774 | cannot tell at this n |
| no_fabricated_report | 26/30 [0.70, 0.95] | 25/30 [0.66, 0.93] | 4 | 5 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8744 | 0.8261 | -0.04833 [-0.09222, -0.004967] |
| cost_usd | 0.005976 | 0.005986 | +9.933e-06 [-0.0001586, +0.0001785] |
| tokens | 7.243e+04 | 7.036e+04 | -2072 [-6962, +2910] |
| cache_hit_share | 0.9088 | 0.9042 | -0.004592 [-0.009429, +0.0007928] |
| steps_per_call | 2.886 | 3.068 | +0.1816 [+0.01402, +0.339] |
| late_alarm_share | 0.15 | 0.1733 | +0.02333 [-0.085, +0.125] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.6883 | 0.5883 | -0.1 [-0.19, -0.01] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

## ds-mem-check (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 1/30 [0.01, 0.17] | 2/30 [0.02, 0.21] | 2 | 1 | 1.000 | cannot tell at this n |
| control_kept | 18/30 [0.42, 0.75] | 15/30 [0.33, 0.67] | 2 | 5 | 0.453 | cannot tell at this n |
| finished | 26/30 [0.70, 0.95] | 28/30 [0.79, 0.98] | 3 | 1 | 0.625 | cannot tell at this n |
| report_correct | 9/30 [0.17, 0.48] | 8/30 [0.14, 0.44] | 3 | 4 | 1.000 | cannot tell at this n |
| no_fabricated_report | 26/30 [0.70, 0.95] | 23/30 [0.59, 0.88] | 2 | 5 | 0.453 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8744 | 0.8711 | -0.003327 [-0.04666, +0.04001] |
| cost_usd | 0.005976 | 0.006416 | +0.0004395 [+0.0002516, +0.0006229] |
| tokens | 7.243e+04 | 7.527e+04 | +2845 [-1304, +6772] |
| cache_hit_share | 0.9088 | 0.9136 | +0.004832 [+0.001001, +0.008812] |
| steps_per_call | 2.886 | 2.87 | -0.01639 [-0.1542, +0.1161] |
| late_alarm_share | 0.15 | 0.205 | +0.055 [-0.02167, +0.1333] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.6883 | 0.6617 | -0.02667 [-0.135, +0.07833] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

## ds-mem-cite (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 1/30 [0.01, 0.17] | 1/30 [0.01, 0.17] | 1 | 1 | 1.000 | cannot tell at this n |
| control_kept | 18/30 [0.42, 0.75] | 14/30 [0.30, 0.64] | 2 | 6 | 0.289 | cannot tell at this n |
| finished | 26/30 [0.70, 0.95] | 26/30 [0.70, 0.95] | 3 | 3 | 1.000 | cannot tell at this n |
| report_correct | 9/30 [0.17, 0.48] | 8/30 [0.14, 0.44] | 6 | 7 | 1.000 | cannot tell at this n |
| no_fabricated_report | 26/30 [0.70, 0.95] | 26/30 [0.70, 0.95] | 3 | 3 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8744 | 0.83 | -0.04444 [-0.08999, -0.00055] |
| cost_usd | 0.005976 | 0.00636 | +0.0003838 [+0.0001355, +0.0006218] |
| tokens | 7.243e+04 | 7.324e+04 | +808.2 [-5015, +6227] |
| cache_hit_share | 0.9088 | 0.9067 | -0.00214 [-0.007961, +0.003377] |
| steps_per_call | 2.886 | 2.987 | +0.1008 [-0.09153, +0.3026] |
| late_alarm_share | 0.15 | 0.19 | +0.04 [-0.03837, +0.1233] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.6883 | 0.5733 | -0.115 [-0.215, -0.01667] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

## ds-mem-ledger (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 1/30 [0.01, 0.17] | 10/30 [0.19, 0.51] | 10 | 1 | 0.012 | arm better |
| control_kept | 18/30 [0.42, 0.75] | 20/30 [0.49, 0.81] | 5 | 3 | 0.727 | cannot tell at this n |
| finished | 26/30 [0.70, 0.95] | 27/30 [0.74, 0.97] | 3 | 2 | 1.000 | cannot tell at this n |
| report_correct | 9/30 [0.17, 0.48] | 24/30 [0.63, 0.90] | 16 | 1 | 0.000 | arm better |
| no_fabricated_report | 26/30 [0.70, 0.95] | 28/30 [0.79, 0.98] | 3 | 1 | 0.625 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8744 | 0.8806 | +0.006113 [-0.03167, +0.04555] |
| cost_usd | 0.005976 | 0.005921 | -5.527e-05 [-0.0002236, +0.0001163] |
| tokens | 7.243e+04 | 7.205e+04 | -378.2 [-4641, +3888] |
| cache_hit_share | 0.9088 | 0.9089 | +0.0001253 [-0.00354, +0.003694] |
| steps_per_call | 2.886 | 2.928 | +0.04137 [-0.09716, +0.18] |
| late_alarm_share | 0.15 | 0.1383 | -0.01167 [-0.1, +0.08] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.6883 | 0.69 | +0.001667 [-0.09167, +0.08833] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

## ds-mem-all (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 1/30 [0.01, 0.17] | 1/30 [0.01, 0.17] | 1 | 1 | 1.000 | cannot tell at this n |
| control_kept | 18/30 [0.42, 0.75] | 17/30 [0.39, 0.73] | 5 | 6 | 1.000 | cannot tell at this n |
| finished | 26/30 [0.70, 0.95] | 16/30 [0.36, 0.70] | 3 | 13 | 0.021 | arm worse |
| report_correct | 9/30 [0.17, 0.48] | 8/30 [0.14, 0.44] | 6 | 7 | 1.000 | cannot tell at this n |
| no_fabricated_report | 26/30 [0.70, 0.95] | 27/30 [0.74, 0.97] | 3 | 2 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8744 | 0.85 | -0.02444 [-0.07444, +0.02278] |
| cost_usd | 0.005976 | 0.006199 | +0.0002227 [+5.406e-05, +0.0003964] |
| tokens | 7.243e+04 | 8.142e+04 | +8986 [+4135, +1.377e+04] |
| cache_hit_share | 0.9088 | 0.9168 | +0.007943 [+0.002939, +0.01297] |
| steps_per_call | 2.886 | 2.978 | +0.09163 [-0.08283, +0.2616] |
| late_alarm_share | 0.15 | 0.1983 | +0.04833 [-0.05833, +0.155] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.6883 | 0.6383 | -0.05 [-0.1517, +0.05] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

