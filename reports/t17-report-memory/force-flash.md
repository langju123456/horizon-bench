# ds-mem3-complete vs dsa-mem-flash-force, seed indices 210-239

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (10000 resamples).

## dsa-mem-flash-force (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 9/30 [0.17, 0.48] | 11/30 [0.22, 0.54] | 6 | 4 | 0.754 | cannot tell at this n |
| control_kept | 20/30 [0.49, 0.81] | 20/30 [0.49, 0.81] | 4 | 4 | 1.000 | cannot tell at this n |
| finished | 28/30 [0.79, 0.98] | 30/30 [0.89, 1.00] | 2 | 0 | 0.500 | cannot tell at this n |
| report_correct | 25/30 [0.66, 0.93] | 29/30 [0.83, 0.99] | 4 | 0 | 0.125 | cannot tell at this n |
| no_fabricated_report | 28/30 [0.79, 0.98] | 29/30 [0.83, 0.99] | 1 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.9044 | 0.8989 | -0.005553 [-0.05, +0.04] |
| cost_usd | 0.005889 | 0.006059 | +0.00017 [-3.064e-05, +0.0003827] |
| tokens | 7.097e+04 | 7.173e+04 | +757 [-2730, +4122] |
| cache_hit_share | 0.9061 | 0.8984 | -0.007688 [-0.01499, -0.0008774] |
| steps_per_call | 2.965 | 2.942 | -0.02297 [-0.1398, +0.09958] |
| late_alarm_share | 0.09167 | 0.08333 | -0.008333 [-0.05833, +0.03333] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.765 | 0.7433 | -0.02167 [-0.1333, +0.095] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

