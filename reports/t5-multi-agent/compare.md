# ds-flash-h60 vs ds-flash-split, ds-flash-split-k8, seed indices 0-29

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (5000 resamples).

## ds-flash-split (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 15/30 [0.33, 0.67] | 17/30 [0.39, 0.73] | 7 | 5 | 0.774 | cannot tell at this n |
| finished | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| report_correct | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| no_fabricated_report | 30/30 [0.89, 1.00] | 30/30 [0.89, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8228 | 0.87 | +0.04723 [-0.009983, +0.1039] |
| cost_usd | 0.005476 | 0.005974 | +0.0004978 [+0.0003008, +0.0006921] |
| tokens | 6.421e+04 | 6.207e+04 | -2140 [-5916, +1664] |
| cache_hit_share | 0.9124 | 0.8965 | -0.01589 [-0.01912, -0.0126] |
| steps_per_call | 3.044 | 2.222 | -0.8222 [-0.953, -0.6944] |
| late_alarm_share | 0.1217 | 0.8433 | +0.7217 [+0.6367, +0.8] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 0.6667 | -0.3333 [-0.5, -0.1667] |
| band_after_reset | 0.57 | 0.675 | +0.105 [-0.05, +0.2583] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 2.633 | +2.633 [+2.267, +3] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

## ds-flash-split-k8 (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 15/30 [0.33, 0.67] | 21/30 [0.52, 0.83] | 10 | 4 | 0.180 | cannot tell at this n |
| finished | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| report_correct | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| no_fabricated_report | 30/30 [0.89, 1.00] | 30/30 [0.89, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8228 | 0.91 | +0.08723 [+0.03276, +0.1428] |
| cost_usd | 0.005476 | 0.005975 | +0.0004992 [+0.0003325, +0.0006643] |
| tokens | 6.421e+04 | 6.823e+04 | +4025 [+765.3, +7174] |
| cache_hit_share | 0.9124 | 0.9089 | -0.003514 [-0.006436, -0.0003775] |
| steps_per_call | 3.044 | 2.173 | -0.871 [-0.9963, -0.7509] |
| late_alarm_share | 0.1217 | 0.9417 | +0.82 [+0.7333, +0.9] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 0.3 | -0.7 [-0.8667, -0.5333] |
| band_after_reset | 0.57 | 0.745 | +0.175 [+0.02167, +0.3233] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 2.867 | +2.867 [+2.533, +3.2] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

