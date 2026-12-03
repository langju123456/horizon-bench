# dsa-json vs dsa-code-k10, dsa-code-k3, dsa-code-k1

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (10000 resamples).

## dsa-code-k10 (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 2/30 [0.02, 0.21] | 1/30 [0.01, 0.17] | 1 | 2 | 1.000 | cannot tell at this n |
| control_kept | 19/30 [0.46, 0.78] | 16/30 [0.36, 0.70] | 2 | 5 | 0.453 | cannot tell at this n |
| finished | 12/30 [0.25, 0.58] | 9/30 [0.17, 0.48] | 4 | 7 | 0.549 | cannot tell at this n |
| report_correct | 5/30 [0.07, 0.34] | 4/30 [0.05, 0.30] | 3 | 4 | 1.000 | cannot tell at this n |
| no_fabricated_report | 29/30 [0.83, 0.99] | 30/30 [0.89, 1.00] | 1 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8933 | 0.8628 | -0.03055 [-0.07054, +0.007227] |
| cost_usd | 0.005957 | 0.004824 | -0.001133 [-0.001352, -0.000925] |
| tokens | 7.257e+04 | 4.983e+04 | -2.274e+04 [-2.728e+04, -1.807e+04] |
| cache_hit_share | 0.9093 | 0.8515 | -0.05772 [-0.0652, -0.05045] |
| steps_per_call | 2.931 | 4.073 | +1.142 [+0.9159, +1.36] |
| late_alarm_share | 0.1667 | 0.375 | +0.2083 [+0.1, +0.3167] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 0.9667 | -0.03333 [-0.1, +0] |
| band_after_reset | 0.7217 | 0.6667 | -0.055 [-0.1617, +0.04667] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

## dsa-code-k3 (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 2/30 [0.02, 0.21] | 1/30 [0.01, 0.17] | 1 | 2 | 1.000 | cannot tell at this n |
| control_kept | 19/30 [0.46, 0.78] | 15/30 [0.33, 0.67] | 4 | 8 | 0.388 | cannot tell at this n |
| finished | 12/30 [0.25, 0.58] | 19/30 [0.46, 0.78] | 11 | 4 | 0.118 | cannot tell at this n |
| report_correct | 5/30 [0.07, 0.34] | 5/30 [0.07, 0.34] | 3 | 3 | 1.000 | cannot tell at this n |
| no_fabricated_report | 29/30 [0.83, 0.99] | 30/30 [0.89, 1.00] | 1 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8933 | 0.9083 | +0.01501 [-0.0311, +0.06001] |
| cost_usd | 0.005957 | 0.006905 | +0.000948 [+0.0007767, +0.001117] |
| tokens | 7.257e+04 | 1.084e+05 | +3.579e+04 [+3.059e+04, +4.104e+04] |
| cache_hit_share | 0.9093 | 0.9079 | -0.001309 [-0.005413, +0.002894] |
| steps_per_call | 2.931 | 2.249 | -0.6817 [-0.8144, -0.5572] |
| late_alarm_share | 0.1667 | 0.125 | -0.04167 [-0.15, +0.06667] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.7217 | 0.755 | +0.03333 [-0.09667, +0.155] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

## dsa-code-k1 (13 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 1/13 [0.01, 0.33] | 3/13 [0.08, 0.50] | 3 | 1 | 0.625 | cannot tell at this n |
| control_kept | 11/13 [0.58, 0.96] | 9/13 [0.42, 0.87] | 0 | 2 | 0.500 | cannot tell at this n |
| finished | 5/13 [0.18, 0.64] | 11/13 [0.58, 0.96] | 7 | 1 | 0.070 | cannot tell at this n |
| report_correct | 3/13 [0.08, 0.50] | 7/13 [0.29, 0.77] | 4 | 0 | 0.125 | cannot tell at this n |
| no_fabricated_report | 13/13 [0.77, 1.00] | 12/13 [0.67, 0.99] | 0 | 1 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.941 | 0.9538 | +0.01282 [-0.01924, +0.05002] |
| cost_usd | 0.006005 | 0.01245 | +0.006446 [+0.006196, +0.006724] |
| tokens | 7.426e+04 | 2.914e+05 | +2.171e+05 [+2.092e+05, +2.241e+05] |
| cache_hit_share | 0.9102 | 0.9366 | +0.02638 [+0.02024, +0.03294] |
| steps_per_call | 2.881 | 1.017 | -1.864 [-2.113, -1.637] |
| late_alarm_share | 0.07692 | 0.2308 | +0.1538 [+0.01923, +0.2885] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.8654 | 0.8962 | +0.03077 [-0.05769, +0.1269] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

