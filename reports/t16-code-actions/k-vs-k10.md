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

## dsa-code-k1 (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 1/30 [0.01, 0.17] | 6/30 [0.10, 0.37] | 6 | 1 | 0.125 | cannot tell at this n |
| control_kept | 16/30 [0.36, 0.70] | 21/30 [0.52, 0.83] | 8 | 3 | 0.227 | cannot tell at this n |
| finished | 9/30 [0.17, 0.48] | 26/30 [0.70, 0.95] | 18 | 1 | 0.000 | arm better |
| report_correct | 4/30 [0.05, 0.30] | 16/30 [0.36, 0.70] | 12 | 0 | 0.000 | arm better |
| no_fabricated_report | 30/30 [0.89, 1.00] | 27/30 [0.74, 0.97] | 0 | 3 | 0.250 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8628 | 0.9356 | +0.07278 [+0.03223, +0.1139] |
| cost_usd | 0.004824 | 0.01237 | +0.007547 [+0.007341, +0.007757] |
| tokens | 4.983e+04 | 2.911e+05 | +2.413e+05 [+2.371e+05, +2.453e+05] |
| cache_hit_share | 0.8515 | 0.9363 | +0.08476 [+0.0785, +0.09151] |
| steps_per_call | 4.073 | 1.017 | -3.056 [-3.218, -2.911] |
| late_alarm_share | 0.375 | 0.2467 | -0.1283 [-0.2483, +0] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 0.9667 | 1 | +0.03333 [+0, +0.1] |
| band_after_reset | 0.6667 | 0.8733 | +0.2067 [+0.1083, +0.315] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

