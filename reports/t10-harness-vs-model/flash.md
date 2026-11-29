# ds-flash-h60 vs ds-flash-full, ds-flash-full-offload, seed indices 0-29

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (5000 resamples).

## ds-flash-full (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/30 [0.00, 0.11] | 1/30 [0.01, 0.17] | 1 | 0 | 1.000 | cannot tell at this n |
| control_kept | 15/30 [0.33, 0.67] | 26/30 [0.70, 0.95] | 11 | 0 | 0.001 | arm better |
| finished | 0/30 [0.00, 0.11] | 7/30 [0.12, 0.41] | 7 | 0 | 0.016 | arm better |
| report_correct | 0/30 [0.00, 0.11] | 1/30 [0.01, 0.17] | 1 | 0 | 1.000 | cannot tell at this n |
| no_fabricated_report | 30/30 [0.89, 1.00] | 29/30 [0.83, 0.99] | 0 | 1 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8228 | 0.9517 | +0.1289 [+0.08167, +0.1811] |
| cost_usd | 0.005476 | 0.005926 | +0.0004495 [+0.0003054, +0.000597] |
| tokens | 6.421e+04 | 7.4e+04 | +9794 [+6765, +1.279e+04] |
| cache_hit_share | 0.9124 | 0.9126 | +0.0001283 [-0.002797, +0.003141] |
| steps_per_call | 3.044 | 2.9 | -0.1441 [-0.252, -0.03832] |
| reasoning_tokens | 0 | 0 | +0 [+0, +0] |
| late_alarm_share | 0.1217 | 0.1667 | +0.045 [-0.04667, +0.1383] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.57 | 0.8583 | +0.2883 [+0.17, +0.4183] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

## ds-flash-full-offload (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/30 [0.00, 0.11] | 2/30 [0.02, 0.21] | 2 | 0 | 0.500 | cannot tell at this n |
| control_kept | 15/30 [0.33, 0.67] | 29/30 [0.83, 0.99] | 15 | 1 | 0.001 | arm better |
| finished | 0/30 [0.00, 0.11] | 22/30 [0.56, 0.86] | 22 | 0 | 0.000 | arm better |
| report_correct | 0/30 [0.00, 0.11] | 4/30 [0.05, 0.30] | 4 | 0 | 0.125 | cannot tell at this n |
| no_fabricated_report | 30/30 [0.89, 1.00] | 25/30 [0.66, 0.93] | 0 | 5 | 0.062 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8228 | 0.9878 | +0.165 [+0.1089, +0.2217] |
| cost_usd | 0.005476 | 0.005808 | +0.000332 [+0.0001741, +0.0004913] |
| tokens | 6.421e+04 | 6.356e+04 | -650 [-3808, +2401] |
| cache_hit_share | 0.9124 | 0.902 | -0.01046 [-0.01385, -0.007214] |
| steps_per_call | 3.044 | 3.519 | +0.4745 [+0.3431, +0.6049] |
| reasoning_tokens | 0 | 0 | +0 [+0, +0] |
| late_alarm_share | 0.1217 | 0.08333 | -0.03833 [-0.1217, +0.03833] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.57 | 0.9633 | +0.3933 [+0.245, +0.5367] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

