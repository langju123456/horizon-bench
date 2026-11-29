# ds-flash-full-pq-120 vs ds-flash-full-ab-budget, ds-flash-full-ab-reflect, ds-flash-full-ab-no-alarm-text, seed indices 90-119

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (3000 resamples).

## ds-flash-full-ab-budget (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 2/30 [0.02, 0.21] | 2/30 [0.02, 0.21] | 1 | 1 | 1.000 | cannot tell at this n |
| control_kept | 16/30 [0.36, 0.70] | 16/30 [0.36, 0.70] | 4 | 4 | 1.000 | cannot tell at this n |
| finished | 30/30 [0.89, 1.00] | 28/30 [0.79, 0.98] | 0 | 2 | 0.500 | cannot tell at this n |
| report_correct | 14/30 [0.30, 0.64] | 13/30 [0.27, 0.61] | 5 | 6 | 1.000 | cannot tell at this n |
| no_fabricated_report | 26/30 [0.70, 0.95] | 25/30 [0.66, 0.93] | 4 | 5 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8533 | 0.8717 | +0.01833 [-0.03778, +0.075] |
| cost_usd | 0.006841 | 0.005941 | -0.0009008 [-0.001131, -0.0006745] |
| tokens | 8.535e+04 | 7.2e+04 | -1.335e+04 [-1.883e+04, -7960] |
| cache_hit_share | 0.919 | 0.9122 | -0.006781 [-0.01057, -0.003102] |
| steps_per_call | 2.584 | 2.897 | +0.3126 [+0.1693, +0.463] |
| late_alarm_share | 0.1417 | 0.2433 | +0.1017 [-0.001667, +0.2067] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.6517 | 0.6917 | +0.04 [-0.07337, +0.16] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

## ds-flash-full-ab-reflect (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 2/30 [0.02, 0.21] | 2/30 [0.02, 0.21] | 2 | 2 | 1.000 | cannot tell at this n |
| control_kept | 16/30 [0.36, 0.70] | 18/30 [0.42, 0.75] | 4 | 2 | 0.688 | cannot tell at this n |
| finished | 30/30 [0.89, 1.00] | 21/30 [0.52, 0.83] | 0 | 9 | 0.004 | arm worse |
| report_correct | 14/30 [0.30, 0.64] | 8/30 [0.14, 0.44] | 3 | 9 | 0.146 | cannot tell at this n |
| no_fabricated_report | 26/30 [0.70, 0.95] | 24/30 [0.63, 0.90] | 3 | 5 | 0.727 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8533 | 0.8533 | +3.701e-18 [-0.05056, +0.04778] |
| cost_usd | 0.006841 | 0.006834 | -7.267e-06 [-0.0002232, +0.0001917] |
| tokens | 8.535e+04 | 8.186e+04 | -3491 [-8860, +1495] |
| cache_hit_share | 0.919 | 0.9139 | -0.005045 [-0.009349, -0.0008833] |
| steps_per_call | 2.584 | 2.716 | +0.1319 [+0.01345, +0.263] |
| late_alarm_share | 0.1417 | 0.15 | +0.008333 [-0.075, +0.08333] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.6517 | 0.655 | +0.003333 [-0.1267, +0.1183] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

## ds-flash-full-ab-no-alarm-text (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 2/30 [0.02, 0.21] | 2/30 [0.02, 0.21] | 2 | 2 | 1.000 | cannot tell at this n |
| control_kept | 16/30 [0.36, 0.70] | 16/30 [0.36, 0.70] | 4 | 4 | 1.000 | cannot tell at this n |
| finished | 30/30 [0.89, 1.00] | 30/30 [0.89, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |
| report_correct | 14/30 [0.30, 0.64] | 15/30 [0.33, 0.67] | 7 | 6 | 1.000 | cannot tell at this n |
| no_fabricated_report | 26/30 [0.70, 0.95] | 26/30 [0.70, 0.95] | 2 | 2 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8533 | 0.8767 | +0.02334 [-0.02221, +0.07057] |
| cost_usd | 0.006841 | 0.006812 | -2.947e-05 [-0.0002437, +0.0001795] |
| tokens | 8.535e+04 | 8.119e+04 | -4164 [-1.044e+04, +1101] |
| cache_hit_share | 0.919 | 0.9166 | -0.002332 [-0.006598, +0.001399] |
| steps_per_call | 2.584 | 2.673 | +0.08869 [-0.03092, +0.2256] |
| reasoning_tokens | 0 | 0 | +0 [+0, +0] |
| late_alarm_share | 0.1417 | 0.1717 | +0.03 [-0.06667, +0.1333] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.6517 | 0.6967 | +0.045 [-0.06833, +0.1567] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

