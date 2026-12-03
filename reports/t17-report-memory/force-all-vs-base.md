# ds-mem-base vs dsa-mem-all-force, seed indices 180-209

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (10000 resamples).

## dsa-mem-all-force (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 1/30 [0.01, 0.17] | 3/30 [0.03, 0.26] | 3 | 1 | 0.625 | cannot tell at this n |
| control_kept | 18/30 [0.42, 0.75] | 16/30 [0.36, 0.70] | 3 | 5 | 0.727 | cannot tell at this n |
| finished | 26/30 [0.70, 0.95] | 26/30 [0.70, 0.95] | 3 | 3 | 1.000 | cannot tell at this n |
| report_correct | 9/30 [0.17, 0.48] | 16/30 [0.36, 0.70] | 11 | 4 | 0.118 | cannot tell at this n |
| no_fabricated_report | 26/30 [0.70, 0.95] | 29/30 [0.83, 0.99] | 4 | 1 | 0.375 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8744 | 0.8483 | -0.02611 [-0.08333, +0.02558] |
| cost_usd | 0.005976 | 0.007101 | +0.001124 [+0.0009578, +0.001281] |
| tokens | 7.243e+04 | 8.323e+04 | +1.08e+04 [+5836, +1.555e+04] |
| cache_hit_share | 0.9088 | 0.8864 | -0.02239 [-0.02757, -0.01708] |
| steps_per_call | 2.886 | 2.867 | -0.01902 [-0.1761, +0.1321] |
| late_alarm_share | 0.15 | 0.1983 | +0.04833 [-0.035, +0.125] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.6883 | 0.63 | -0.05833 [-0.19, +0.07] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

