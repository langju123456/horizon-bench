# ds-flash-full-120 vs ds-flash-full-pf2, ds-flash-full-pq-120, seed indices 90-119

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (3000 resamples).

## ds-flash-full-pf2 (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 2/30 [0.02, 0.21] | 0/30 [0.00, 0.11] | 0 | 2 | 0.500 | cannot tell at this n |
| control_kept | 19/30 [0.46, 0.78] | 18/30 [0.42, 0.75] | 4 | 5 | 1.000 | cannot tell at this n |
| finished | 11/30 [0.22, 0.54] | 25/30 [0.66, 0.93] | 15 | 1 | 0.001 | arm better |
| report_correct | 6/30 [0.10, 0.37] | 7/30 [0.12, 0.41] | 5 | 4 | 1.000 | cannot tell at this n |
| no_fabricated_report | 29/30 [0.83, 0.99] | 24/30 [0.63, 0.90] | 1 | 6 | 0.125 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8822 | 0.8817 | -0.0005567 [-0.06666, +0.06889] |
| cost_usd | 0.006001 | 0.006167 | +0.0001667 [-9.573e-06, +0.0003335] |
| tokens | 7.148e+04 | 7.475e+04 | +3266 [-553.1, +7328] |
| cache_hit_share | 0.9079 | 0.9124 | +0.00456 [+0.0009531, +0.008257] |
| steps_per_call | 2.984 | 2.851 | -0.1331 [-0.2658, -0.006577] |
| late_alarm_share | 0.175 | 0.2467 | +0.07167 [-0.04504, +0.1917] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.7117 | 0.6783 | -0.03333 [-0.1867, +0.1283] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

## ds-flash-full-pq-120 (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 2/30 [0.02, 0.21] | 2/30 [0.02, 0.21] | 2 | 2 | 1.000 | cannot tell at this n |
| control_kept | 19/30 [0.46, 0.78] | 16/30 [0.36, 0.70] | 3 | 6 | 0.508 | cannot tell at this n |
| finished | 11/30 [0.22, 0.54] | 30/30 [0.89, 1.00] | 19 | 0 | 0.000 | arm better |
| report_correct | 6/30 [0.10, 0.37] | 14/30 [0.30, 0.64] | 9 | 1 | 0.021 | arm better |
| no_fabricated_report | 29/30 [0.83, 0.99] | 26/30 [0.70, 0.95] | 1 | 4 | 0.375 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8822 | 0.8533 | -0.02889 [-0.09168, +0.03444] |
| cost_usd | 0.006001 | 0.006841 | +0.0008407 [+0.000624, +0.001054] |
| tokens | 7.148e+04 | 8.535e+04 | +1.387e+04 [+9140, +1.868e+04] |
| cache_hit_share | 0.9079 | 0.919 | +0.01112 [+0.007389, +0.01501] |
| steps_per_call | 2.984 | 2.584 | -0.4 [-0.5515, -0.2516] |
| late_alarm_share | 0.175 | 0.1417 | -0.03333 [-0.1333, +0.06667] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.7117 | 0.6517 | -0.06 [-0.21, +0.09167] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

