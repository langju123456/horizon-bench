# ds-mem-ledger vs ds-mem-complete, ds-mem-autofill, seed indices 180-209

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (10000 resamples).

## ds-mem-complete (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 10/30 [0.19, 0.51] | 12/30 [0.25, 0.58] | 4 | 2 | 0.688 | cannot tell at this n |
| control_kept | 20/30 [0.49, 0.81] | 16/30 [0.36, 0.70] | 2 | 6 | 0.289 | cannot tell at this n |
| finished | 27/30 [0.74, 0.97] | 30/30 [0.89, 1.00] | 3 | 0 | 0.250 | cannot tell at this n |
| report_correct | 24/30 [0.63, 0.90] | 30/30 [0.89, 1.00] | 6 | 0 | 0.031 | arm better |
| no_fabricated_report | 28/30 [0.79, 0.98] | 30/30 [0.89, 1.00] | 2 | 0 | 0.500 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8806 | 0.8717 | -0.008893 [-0.04444, +0.02557] |
| cost_usd | 0.005921 | 0.005906 | -1.55e-05 [-0.0001589, +0.0001307] |
| tokens | 7.205e+04 | 6.978e+04 | -2275 [-6265, +1849] |
| cache_hit_share | 0.9089 | 0.9028 | -0.006166 [-0.01193, -0.0008931] |
| steps_per_call | 2.928 | 3.072 | +0.1442 [-0.01254, +0.3045] |
| late_alarm_share | 0.1383 | 0.1317 | -0.006667 [-0.085, +0.07167] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.69 | 0.65 | -0.04 [-0.1367, +0.055] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

## ds-mem-autofill (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 10/30 [0.19, 0.51] | 14/30 [0.30, 0.64] | 9 | 5 | 0.424 | cannot tell at this n |
| control_kept | 20/30 [0.49, 0.81] | 21/30 [0.52, 0.83] | 3 | 2 | 1.000 | cannot tell at this n |
| finished | 27/30 [0.74, 0.97] | 26/30 [0.70, 0.95] | 2 | 3 | 1.000 | cannot tell at this n |
| report_correct | 24/30 [0.63, 0.90] | 26/30 [0.70, 0.95] | 5 | 3 | 0.727 | cannot tell at this n |
| no_fabricated_report | 28/30 [0.79, 0.98] | 30/30 [0.89, 1.00] | 2 | 0 | 0.500 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8806 | 0.8728 | -0.007777 [-0.04112, +0.02611] |
| cost_usd | 0.005921 | 0.006055 | +0.0001342 [-5.268e-06, +0.0002737] |
| tokens | 7.205e+04 | 7.46e+04 | +2550 [-1067, +6109] |
| cache_hit_share | 0.9089 | 0.9068 | -0.00209 [-0.006215, +0.001989] |
| steps_per_call | 2.928 | 2.843 | -0.08442 [-0.2081, +0.03413] |
| late_alarm_share | 0.1383 | 0.07167 | -0.06667 [-0.1583, +0.025] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.69 | 0.68 | -0.01 [-0.1, +0.08167] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

