# ds-flash-full-180 vs dsa-json, seed indices 150-179

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (10000 resamples).

## dsa-json (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 2/30 [0.02, 0.21] | 2/30 [0.02, 0.21] | 1 | 1 | 1.000 | cannot tell at this n |
| control_kept | 15/30 [0.33, 0.67] | 19/30 [0.46, 0.78] | 6 | 2 | 0.289 | cannot tell at this n |
| finished | 10/30 [0.19, 0.51] | 12/30 [0.25, 0.58] | 8 | 6 | 0.791 | cannot tell at this n |
| report_correct | 4/30 [0.05, 0.30] | 5/30 [0.07, 0.34] | 3 | 2 | 1.000 | cannot tell at this n |
| no_fabricated_report | 26/30 [0.70, 0.95] | 29/30 [0.83, 0.99] | 4 | 1 | 0.375 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8589 | 0.8933 | +0.03444 [-0.005003, +0.07555] |
| cost_usd | 0.005995 | 0.005957 | -3.793e-05 [-0.0001663, +9.514e-05] |
| tokens | 7.221e+04 | 7.257e+04 | +363.2 [-3046, +3885] |
| cache_hit_share | 0.9074 | 0.9093 | +0.001859 [-0.001694, +0.005487] |
| steps_per_call | 2.951 | 2.931 | -0.02059 [-0.1675, +0.1215] |
| late_alarm_share | 0.1533 | 0.1667 | +0.01333 [-0.075, +0.09833] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.6533 | 0.7217 | +0.06833 [-0.035, +0.18] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

