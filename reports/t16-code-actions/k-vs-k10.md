# dsa-code-k10 vs dsa-code-k3, dsa-code-k1

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (10000 resamples).

## dsa-code-k3 (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 1/30 [0.01, 0.17] | 1/30 [0.01, 0.17] | 1 | 1 | 1.000 | cannot tell at this n |
| control_kept | 16/30 [0.36, 0.70] | 15/30 [0.33, 0.67] | 6 | 7 | 1.000 | cannot tell at this n |
| finished | 9/30 [0.17, 0.48] | 19/30 [0.46, 0.78] | 13 | 3 | 0.021 | arm better |
| report_correct | 4/30 [0.05, 0.30] | 5/30 [0.07, 0.34] | 4 | 3 | 1.000 | cannot tell at this n |
| no_fabricated_report | 30/30 [0.89, 1.00] | 30/30 [0.89, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8628 | 0.9083 | +0.04556 [+0.003337, +0.08944] |
| cost_usd | 0.004824 | 0.006905 | +0.002081 [+0.001882, +0.002296] |
| tokens | 4.983e+04 | 1.084e+05 | +5.854e+04 [+5.256e+04, +6.464e+04] |
| cache_hit_share | 0.8515 | 0.9079 | +0.05641 [+0.04939, +0.06402] |
| steps_per_call | 4.073 | 2.249 | -1.824 [-2.004, -1.662] |
| late_alarm_share | 0.375 | 0.125 | -0.25 [-0.35, -0.1583] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 0.9667 | 1 | +0.03333 [+0, +0.1] |
| band_after_reset | 0.6667 | 0.755 | +0.08833 [-0.02833, +0.2083] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

## dsa-code-k1 (13 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/13 [0.00, 0.23] | 3/13 [0.08, 0.50] | 3 | 0 | 0.250 | cannot tell at this n |
| control_kept | 7/13 [0.29, 0.77] | 9/13 [0.42, 0.87] | 4 | 2 | 0.688 | cannot tell at this n |
| finished | 3/13 [0.08, 0.50] | 11/13 [0.58, 0.96] | 8 | 0 | 0.008 | arm better |
| report_correct | 2/13 [0.04, 0.42] | 7/13 [0.29, 0.77] | 5 | 0 | 0.062 | cannot tell at this n |
| no_fabricated_report | 13/13 [0.77, 1.00] | 12/13 [0.67, 0.99] | 0 | 1 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8769 | 0.9538 | +0.07692 [+0.02435, +0.132] |
| cost_usd | 0.004831 | 0.01245 | +0.007619 [+0.007257, +0.007982] |
| tokens | 5.008e+04 | 2.914e+05 | +2.413e+05 [+2.336e+05, +2.478e+05] |
| cache_hit_share | 0.8532 | 0.9366 | +0.08339 [+0.07342, +0.09309] |
| steps_per_call | 4.04 | 1.017 | -3.023 [-3.263, -2.791] |
| late_alarm_share | 0.2885 | 0.2308 | -0.05769 [-0.25, +0.1346] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.6769 | 0.8962 | +0.2192 [+0.06923, +0.3769] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

