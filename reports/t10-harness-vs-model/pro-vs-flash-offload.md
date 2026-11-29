# ds-flash-full-offload vs ds-pro-full-offload

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (5000 resamples).

## ds-pro-full-offload (10 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 1/10 [0.02, 0.40] | 0/10 [0.00, 0.28] | 0 | 1 | 1.000 | cannot tell at this n |
| control_kept | 9/10 [0.60, 0.98] | 10/10 [0.72, 1.00] | 1 | 0 | 1.000 | cannot tell at this n |
| finished | 6/10 [0.31, 0.83] | 8/10 [0.49, 0.94] | 2 | 0 | 0.500 | cannot tell at this n |
| report_correct | 2/10 [0.06, 0.51] | 2/10 [0.06, 0.51] | 1 | 1 | 1.000 | cannot tell at this n |
| no_fabricated_report | 10/10 [0.72, 1.00] | 10/10 [0.72, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.9717 | 0.9967 | +0.025 [-0.00999, +0.08499] |
| cost_usd | 0.005785 | 0.02052 | +0.01473 [+0.01367, +0.01578] |
| tokens | 6.376e+04 | 5.971e+04 | -4050 [-1.123e+04, +791.1] |
| cache_hit_share | 0.9002 | 0.9061 | +0.005826 [-0.001372, +0.0115] |
| steps_per_call | 3.519 | 3.673 | +0.1542 [-0.08188, +0.4798] |
| late_alarm_share | 0.15 | 0.4 | +0.25 [+0.025, +0.475] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 0.7 | -0.3 [-0.6, +0] |
| band_after_reset | 0.915 | 0.99 | +0.075 [-0.03, +0.255] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

