# ds-mem-base vs dsa-mem-autofill-force, seed indices 180-209

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (10000 resamples).

## dsa-mem-autofill-force (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 1/30 [0.01, 0.17] | 12/30 [0.25, 0.58] | 11 | 0 | 0.001 | arm better |
| control_kept | 18/30 [0.42, 0.75] | 19/30 [0.46, 0.78] | 3 | 2 | 1.000 | cannot tell at this n |
| finished | 26/30 [0.70, 0.95] | 30/30 [0.89, 1.00] | 4 | 0 | 0.125 | cannot tell at this n |
| report_correct | 9/30 [0.17, 0.48] | 29/30 [0.83, 0.99] | 20 | 0 | 0.000 | arm better |
| no_fabricated_report | 26/30 [0.70, 0.95] | 29/30 [0.83, 0.99] | 3 | 0 | 0.250 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8744 | 0.8672 | -0.007223 [-0.03945, +0.02945] |
| cost_usd | 0.005976 | 0.006347 | +0.0003704 [+0.0001329, +0.0005877] |
| tokens | 7.243e+04 | 7.294e+04 | +510.8 [-3793, +4461] |
| cache_hit_share | 0.9088 | 0.8913 | -0.01754 [-0.0256, -0.009301] |
| steps_per_call | 2.886 | 2.879 | -0.007406 [-0.153, +0.12] |
| late_alarm_share | 0.15 | 0.09667 | -0.05333 [-0.1617, +0.04671] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.6883 | 0.68 | -0.008333 [-0.095, +0.075] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

