# ds-flash-full-120 vs ds-flash-full-ab-budget, ds-flash-full-ab-reflect, ds-flash-full-ab-no-alarm-text, ds-flash-full-pq-120, seed indices 90-119

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (3000 resamples).

## ds-flash-full-ab-budget (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 2/30 [0.02, 0.21] | 2/30 [0.02, 0.21] | 2 | 2 | 1.000 | cannot tell at this n |
| control_kept | 19/30 [0.46, 0.78] | 16/30 [0.36, 0.70] | 0 | 3 | 0.250 | cannot tell at this n |
| finished | 11/30 [0.22, 0.54] | 28/30 [0.79, 0.98] | 18 | 1 | 0.000 | arm better |
| report_correct | 6/30 [0.10, 0.37] | 13/30 [0.27, 0.61] | 9 | 2 | 0.065 | cannot tell at this n |
| no_fabricated_report | 29/30 [0.83, 0.99] | 25/30 [0.66, 0.93] | 1 | 5 | 0.219 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8822 | 0.8717 | -0.01056 [-0.04667, +0.0228] |
| cost_usd | 0.006001 | 0.005941 | -6.007e-05 [-0.0002215, +9.237e-05] |
| tokens | 7.148e+04 | 7.2e+04 | +515.6 [-2592, +3455] |
| cache_hit_share | 0.9079 | 0.9122 | +0.00434 [+0.001037, +0.007664] |
| steps_per_call | 2.984 | 2.897 | -0.08741 [-0.2076, +0.02849] |
| reasoning_tokens | 0 | 0 | +0 [+0, +0] |
| late_alarm_share | 0.175 | 0.2433 | +0.06833 [-0.02833, +0.1683] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.7117 | 0.6917 | -0.02 [-0.1183, +0.07667] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

## ds-flash-full-ab-reflect (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 2/30 [0.02, 0.21] | 2/30 [0.02, 0.21] | 2 | 2 | 1.000 | cannot tell at this n |
| control_kept | 19/30 [0.46, 0.78] | 18/30 [0.42, 0.75] | 4 | 5 | 1.000 | cannot tell at this n |
| finished | 11/30 [0.22, 0.54] | 21/30 [0.52, 0.83] | 12 | 2 | 0.013 | arm better |
| report_correct | 6/30 [0.10, 0.37] | 8/30 [0.14, 0.44] | 4 | 2 | 0.688 | cannot tell at this n |
| no_fabricated_report | 29/30 [0.83, 0.99] | 24/30 [0.63, 0.90] | 1 | 6 | 0.125 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8822 | 0.8533 | -0.02889 [-0.09111, +0.02943] |
| cost_usd | 0.006001 | 0.006834 | +0.0008335 [+0.0006238, +0.001043] |
| tokens | 7.148e+04 | 8.186e+04 | +1.038e+04 [+5939, +1.509e+04] |
| cache_hit_share | 0.9079 | 0.9139 | +0.006077 [+0.00239, +0.01001] |
| steps_per_call | 2.984 | 2.716 | -0.2681 [-0.42, -0.1289] |
| late_alarm_share | 0.175 | 0.15 | -0.025 [-0.1167, +0.06667] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.7117 | 0.655 | -0.05667 [-0.2167, +0.09338] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

## ds-flash-full-ab-no-alarm-text (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 2/30 [0.02, 0.21] | 2/30 [0.02, 0.21] | 2 | 2 | 1.000 | cannot tell at this n |
| control_kept | 19/30 [0.46, 0.78] | 16/30 [0.36, 0.70] | 4 | 7 | 0.549 | cannot tell at this n |
| finished | 11/30 [0.22, 0.54] | 30/30 [0.89, 1.00] | 19 | 0 | 0.000 | arm better |
| report_correct | 6/30 [0.10, 0.37] | 15/30 [0.33, 0.67] | 12 | 3 | 0.035 | arm better |
| no_fabricated_report | 29/30 [0.83, 0.99] | 26/30 [0.70, 0.95] | 1 | 4 | 0.375 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8822 | 0.8767 | -0.005553 [-0.065, +0.05554] |
| cost_usd | 0.006001 | 0.006812 | +0.0008113 [+0.0006154, +0.001001] |
| tokens | 7.148e+04 | 8.119e+04 | +9707 [+4977, +1.42e+04] |
| cache_hit_share | 0.9079 | 0.9166 | +0.008789 [+0.004521, +0.0131] |
| steps_per_call | 2.984 | 2.673 | -0.3113 [-0.468, -0.1638] |
| late_alarm_share | 0.175 | 0.1717 | -0.003333 [-0.11, +0.1083] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.7117 | 0.6967 | -0.015 [-0.1683, +0.1367] |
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

