# ds-pro-h60 vs ds-pro-full, ds-pro-full-offload

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (5000 resamples).

## ds-pro-full (10 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/10 [0.00, 0.28] | 0/10 [0.00, 0.28] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 0/10 [0.00, 0.28] | 6/10 [0.31, 0.83] | 6 | 0 | 0.031 | arm better |
| finished | 0/10 [0.00, 0.28] | 3/10 [0.11, 0.60] | 3 | 0 | 0.250 | cannot tell at this n |
| report_correct | 0/10 [0.00, 0.28] | 1/10 [0.02, 0.40] | 1 | 0 | 1.000 | cannot tell at this n |
| no_fabricated_report | 10/10 [0.72, 1.00] | 10/10 [0.72, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.7333 | 0.8867 | +0.1533 [+0.07001, +0.2367] |
| cost_usd | 0.02006 | 0.02156 | +0.001506 [+0.0007342, +0.00245] |
| tokens | 5.724e+04 | 6.571e+04 | +8469 [+4682, +1.35e+04] |
| cache_hit_share | 0.9117 | 0.911 | -0.0006545 [-0.005412, +0.004418] |
| steps_per_call | 3.34 | 3.12 | -0.2201 [-0.3989, -0.06103] |
| late_alarm_share | 0.615 | 0.5 | -0.115 [-0.3351, +0.145] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 0.5 | 0.2 | -0.3 [-0.7, +0.1] |
| band_after_reset | 0.25 | 0.685 | +0.435 [+0.205, +0.665] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

## ds-pro-full-offload (10 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/10 [0.00, 0.28] | 0/10 [0.00, 0.28] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 0/10 [0.00, 0.28] | 10/10 [0.72, 1.00] | 10 | 0 | 0.002 | arm better |
| finished | 0/10 [0.00, 0.28] | 8/10 [0.49, 0.94] | 8 | 0 | 0.008 | arm better |
| report_correct | 0/10 [0.00, 0.28] | 2/10 [0.06, 0.51] | 2 | 0 | 0.500 | cannot tell at this n |
| no_fabricated_report | 10/10 [0.72, 1.00] | 10/10 [0.72, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.7333 | 0.9967 | +0.2633 [+0.215, +0.315] |
| cost_usd | 0.02006 | 0.02052 | +0.0004644 [-0.0005286, +0.001446] |
| tokens | 5.724e+04 | 5.971e+04 | +2473 [-2566, +7236] |
| cache_hit_share | 0.9117 | 0.9061 | -0.005605 [-0.01158, -0.0001204] |
| steps_per_call | 3.34 | 3.673 | +0.3336 [+0.1115, +0.5636] |
| late_alarm_share | 0.615 | 0.4 | -0.215 [-0.46, +0.000125] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 0.5 | 0.7 | +0.2 [-0.2, +0.6] |
| band_after_reset | 0.25 | 0.99 | +0.74 [+0.635, +0.85] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

