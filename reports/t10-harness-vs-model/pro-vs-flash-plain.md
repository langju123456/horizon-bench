# ds-flash-h60 vs ds-pro-h60

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (5000 resamples).

## ds-pro-h60 (10 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/10 [0.00, 0.28] | 0/10 [0.00, 0.28] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 7/10 [0.40, 0.89] | 0/10 [0.00, 0.28] | 0 | 7 | 0.016 | arm worse |
| finished | 0/10 [0.00, 0.28] | 0/10 [0.00, 0.28] | 0 | 0 | 1.000 | cannot tell at this n |
| report_correct | 0/10 [0.00, 0.28] | 0/10 [0.00, 0.28] | 0 | 0 | 1.000 | cannot tell at this n |
| no_fabricated_report | 10/10 [0.72, 1.00] | 10/10 [0.72, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8767 | 0.7333 | -0.1433 [-0.2233, -0.06501] |
| cost_usd | 0.005433 | 0.02006 | +0.01462 [+0.01381, +0.01557] |
| tokens | 6.328e+04 | 5.724e+04 | -6042 [-1.157e+04, +334.5] |
| cache_hit_share | 0.9095 | 0.9117 | +0.002111 [-0.004596, +0.009383] |
| steps_per_call | 3.044 | 3.34 | +0.296 [+0.02789, +0.5218] |
| late_alarm_share | 0.175 | 0.615 | +0.44 [+0.255, +0.615] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 0.5 | -0.5 [-0.8, -0.2] |
| band_after_reset | 0.655 | 0.25 | -0.405 [-0.635, -0.185] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

