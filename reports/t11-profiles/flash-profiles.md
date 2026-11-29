# ds-flash-full-90 vs ds-flash-full-pf, ds-flash-full-pq, seed indices 60-89

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (3000 resamples).

## ds-flash-full-pf (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 1/30 [0.01, 0.17] | 0/30 [0.00, 0.11] | 0 | 1 | 1.000 | cannot tell at this n |
| control_kept | 16/30 [0.36, 0.70] | 21/30 [0.52, 0.83] | 6 | 1 | 0.125 | cannot tell at this n |
| finished | 10/30 [0.19, 0.51] | 2/30 [0.02, 0.21] | 2 | 10 | 0.039 | arm worse |
| report_correct | 3/30 [0.03, 0.26] | 0/30 [0.00, 0.11] | 0 | 3 | 0.250 | cannot tell at this n |
| no_fabricated_report | 26/30 [0.70, 0.95] | 29/30 [0.83, 0.99] | 4 | 1 | 0.375 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8678 | 0.9028 | +0.035 [-0.0128, +0.08] |
| cost_usd | 0.005982 | 0.006229 | +0.0002469 [+9.773e-05, +0.0004052] |
| tokens | 7.151e+04 | 7.729e+04 | +5779 [+2222, +9479] |
| cache_hit_share | 0.9084 | 0.9139 | +0.005498 [+0.002502, +0.008484] |
| steps_per_call | 2.961 | 2.806 | -0.155 [-0.2783, -0.02895] |
| late_alarm_share | 0.21 | 0.1417 | -0.06833 [-0.1567, +0.03175] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.7 | 0.755 | +0.055 [-0.04837, +0.1567] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

## ds-flash-full-pq (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 1/30 [0.01, 0.17] | 2/30 [0.02, 0.21] | 1 | 0 | 1.000 | cannot tell at this n |
| control_kept | 16/30 [0.36, 0.70] | 18/30 [0.42, 0.75] | 6 | 4 | 0.754 | cannot tell at this n |
| finished | 10/30 [0.19, 0.51] | 28/30 [0.79, 0.98] | 18 | 0 | 0.000 | arm better |
| report_correct | 3/30 [0.03, 0.26] | 6/30 [0.10, 0.37] | 4 | 1 | 0.375 | cannot tell at this n |
| no_fabricated_report | 26/30 [0.70, 0.95] | 23/30 [0.59, 0.88] | 4 | 7 | 0.549 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8678 | 0.8728 | +0.005 [-0.04945, +0.05666] |
| cost_usd | 0.005982 | 0.006707 | +0.0007246 [+0.0005106, +0.0009426] |
| tokens | 7.151e+04 | 8.203e+04 | +1.052e+04 [+7520, +1.36e+04] |
| cache_hit_share | 0.9084 | 0.916 | +0.007565 [+0.004526, +0.01062] |
| steps_per_call | 2.961 | 2.647 | -0.3147 [-0.3946, -0.2404] |
| late_alarm_share | 0.21 | 0.1083 | -0.1017 [-0.1734, -0.035] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.7 | 0.7067 | +0.006667 [-0.1317, +0.14] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

