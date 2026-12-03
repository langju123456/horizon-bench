# ds-mem-all vs dsa-mem-all-force, seed indices 180-209

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (10000 resamples).

## dsa-mem-all-force (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 1/30 [0.01, 0.17] | 3/30 [0.03, 0.26] | 3 | 1 | 0.625 | cannot tell at this n |
| control_kept | 17/30 [0.39, 0.73] | 16/30 [0.36, 0.70] | 4 | 5 | 1.000 | cannot tell at this n |
| finished | 16/30 [0.36, 0.70] | 26/30 [0.70, 0.95] | 13 | 3 | 0.021 | arm better |
| report_correct | 8/30 [0.14, 0.44] | 16/30 [0.36, 0.70] | 11 | 3 | 0.057 | cannot tell at this n |
| no_fabricated_report | 27/30 [0.74, 0.97] | 29/30 [0.83, 0.99] | 3 | 1 | 0.625 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.85 | 0.8483 | -0.001673 [-0.05557, +0.05166] |
| cost_usd | 0.006199 | 0.007101 | +0.0009014 [+0.0007261, +0.001075] |
| tokens | 8.142e+04 | 8.323e+04 | +1809 [-1577, +5072] |
| cache_hit_share | 0.9168 | 0.8864 | -0.03033 [-0.03505, -0.02517] |
| steps_per_call | 2.978 | 2.867 | -0.1106 [-0.2045, -0.01716] |
| late_alarm_share | 0.1983 | 0.1983 | +0 [-0.1083, +0.1083] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.6383 | 0.63 | -0.008333 [-0.135, +0.1183] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

