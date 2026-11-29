# ds-mem-base vs ds-mem-complete, ds-mem-autofill, seed indices 180-209

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (10000 resamples).

## ds-mem-complete (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 1/30 [0.01, 0.17] | 12/30 [0.25, 0.58] | 12 | 1 | 0.003 | arm better |
| control_kept | 18/30 [0.42, 0.75] | 16/30 [0.36, 0.70] | 1 | 3 | 0.625 | cannot tell at this n |
| finished | 26/30 [0.70, 0.95] | 30/30 [0.89, 1.00] | 4 | 0 | 0.125 | cannot tell at this n |
| report_correct | 9/30 [0.17, 0.48] | 30/30 [0.89, 1.00] | 21 | 0 | 0.000 | arm better |
| no_fabricated_report | 26/30 [0.70, 0.95] | 30/30 [0.89, 1.00] | 4 | 0 | 0.125 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8744 | 0.8717 | -0.00278 [-0.04057, +0.03556] |
| cost_usd | 0.005976 | 0.005906 | -7.077e-05 [-0.0002566, +0.0001124] |
| tokens | 7.243e+04 | 6.978e+04 | -2653 [-7595, +2288] |
| cache_hit_share | 0.9088 | 0.9028 | -0.006041 [-0.01156, -0.0006178] |
| steps_per_call | 2.886 | 3.072 | +0.1856 [+0.008945, +0.3507] |
| late_alarm_share | 0.15 | 0.1317 | -0.01833 [-0.1417, +0.1017] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.6883 | 0.65 | -0.03833 [-0.135, +0.045] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

## ds-mem-autofill (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 1/30 [0.01, 0.17] | 14/30 [0.30, 0.64] | 14 | 1 | 0.001 | arm better |
| control_kept | 18/30 [0.42, 0.75] | 21/30 [0.52, 0.83] | 4 | 1 | 0.375 | cannot tell at this n |
| finished | 26/30 [0.70, 0.95] | 26/30 [0.70, 0.95] | 3 | 3 | 1.000 | cannot tell at this n |
| report_correct | 9/30 [0.17, 0.48] | 26/30 [0.70, 0.95] | 18 | 1 | 0.000 | arm better |
| no_fabricated_report | 26/30 [0.70, 0.95] | 30/30 [0.89, 1.00] | 4 | 0 | 0.125 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8744 | 0.8728 | -0.001663 [-0.03501, +0.03279] |
| cost_usd | 0.005976 | 0.006055 | +7.893e-05 [-9.37e-05, +0.0002556] |
| tokens | 7.243e+04 | 7.46e+04 | +2172 [-2422, +6842] |
| cache_hit_share | 0.9088 | 0.9068 | -0.001964 [-0.006471, +0.00277] |
| steps_per_call | 2.886 | 2.843 | -0.04306 [-0.1994, +0.09969] |
| late_alarm_share | 0.15 | 0.07167 | -0.07833 [-0.1867, +0.02167] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.6883 | 0.68 | -0.008333 [-0.09667, +0.08333] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

