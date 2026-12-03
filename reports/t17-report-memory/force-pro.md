# ds-mem3-pro-complete-one vs dsa-mem-pro-force, seed indices 210-239

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (10000 resamples).

## dsa-mem-pro-force (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/30 [0.00, 0.11] | 1/30 [0.01, 0.17] | 1 | 0 | 1.000 | cannot tell at this n |
| control_kept | 3/30 [0.03, 0.26] | 3/30 [0.03, 0.26] | 3 | 3 | 1.000 | cannot tell at this n |
| finished | 22/30 [0.56, 0.86] | 30/30 [0.89, 1.00] | 8 | 0 | 0.008 | arm better |
| report_correct | 22/30 [0.56, 0.86] | 27/30 [0.74, 0.97] | 7 | 2 | 0.180 | cannot tell at this n |
| no_fabricated_report | 30/30 [0.89, 1.00] | 27/30 [0.74, 0.97] | 0 | 3 | 0.250 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8734 | 0.8994 | +0.02606 [-0.01894, +0.06884] |
| cost_usd | 0.03968 | 0.04224 | +0.002556 [+0.0008053, +0.004404] |
| tokens | 2.543e+05 | 2.51e+05 | -3330 [-8610, +2767] |
| cache_hit_share | 0.9609 | 0.9507 | -0.01024 [-0.01267, -0.007657] |
| steps_per_call | 1.001 | 1 | -0.00113 [-0.002825, +0] |
| late_alarm_share | 0.4317 | 0.3767 | -0.055 [-0.1767, +0.06167] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 0.7333 | 0.6 | -0.1333 [-0.3333, +0.06667] |
| band_after_reset | 0.6661 | 0.755 | +0.08889 [-0.006111, +0.1883] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

