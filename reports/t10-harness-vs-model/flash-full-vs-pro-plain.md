# ds-pro-h60 vs ds-flash-full, ds-flash-full-offload

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (5000 resamples).

## ds-flash-full (10 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/10 [0.00, 0.28] | 0/10 [0.00, 0.28] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 0/10 [0.00, 0.28] | 8/10 [0.49, 0.94] | 8 | 0 | 0.008 | arm better |
| finished | 0/10 [0.00, 0.28] | 2/10 [0.06, 0.51] | 2 | 0 | 0.500 | cannot tell at this n |
| report_correct | 0/10 [0.00, 0.28] | 0/10 [0.00, 0.28] | 0 | 0 | 1.000 | cannot tell at this n |
| no_fabricated_report | 10/10 [0.72, 1.00] | 10/10 [0.72, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.7333 | 0.935 | +0.2017 [+0.1133, +0.2917] |
| cost_usd | 0.02006 | 0.005776 | -0.01428 [-0.0153, -0.01338] |
| tokens | 5.724e+04 | 6.969e+04 | +1.245e+04 [+7236, +1.733e+04] |
| cache_hit_share | 0.9117 | 0.9083 | -0.003344 [-0.008046, +0.001345] |
| steps_per_call | 3.34 | 3.006 | -0.3341 [-0.5211, -0.1152] |
| late_alarm_share | 0.615 | 0.2 | -0.415 [-0.57, -0.255] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 0.5 | 1 | +0.5 [+0.2, +0.8] |
| band_after_reset | 0.25 | 0.805 | +0.555 [+0.3249, +0.78] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

## ds-flash-full-offload (10 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/10 [0.00, 0.28] | 1/10 [0.02, 0.40] | 1 | 0 | 1.000 | cannot tell at this n |
| control_kept | 0/10 [0.00, 0.28] | 9/10 [0.60, 0.98] | 9 | 0 | 0.004 | arm better |
| finished | 0/10 [0.00, 0.28] | 6/10 [0.31, 0.83] | 6 | 0 | 0.031 | arm better |
| report_correct | 0/10 [0.00, 0.28] | 2/10 [0.06, 0.51] | 2 | 0 | 0.500 | cannot tell at this n |
| no_fabricated_report | 10/10 [0.72, 1.00] | 10/10 [0.72, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.7333 | 0.9717 | +0.2383 [+0.1533, +0.315] |
| cost_usd | 0.02006 | 0.005785 | -0.01427 [-0.01517, -0.01346] |
| tokens | 5.724e+04 | 6.376e+04 | +6523 [+311.2, +1.306e+04] |
| cache_hit_share | 0.9117 | 0.9002 | -0.01143 [-0.0179, -0.004127] |
| steps_per_call | 3.34 | 3.519 | +0.1794 [-0.08799, +0.433] |
| reasoning_tokens | 0 | 0 | +0 [+0, +0] |
| late_alarm_share | 0.615 | 0.15 | -0.465 [-0.675, -0.255] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 0.5 | 1 | +0.5 [+0.2, +0.8] |
| band_after_reset | 0.25 | 0.915 | +0.665 [+0.435, +0.85] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

