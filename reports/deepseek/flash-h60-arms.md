# ds-flash-h60 vs ds-flash-guard, ds-flash-tool, ds-flash-think, ds-pro-h60

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (5000 resamples).

## ds-flash-guard (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 15/30 [0.33, 0.67] | 25/30 [0.66, 0.93] | 12 | 2 | 0.013 | arm better |
| finished | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| report_correct | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| no_fabricated_report | 30/30 [0.89, 1.00] | 30/30 [0.89, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8228 | 0.9361 | +0.1133 [+0.06, +0.1689] |
| cost_usd | 0.005476 | 0.005448 | -2.843e-05 [-0.0001665, +0.0001088] |
| tokens | 6.421e+04 | 7.067e+04 | +6465 [+2640, +1.045e+04] |
| cache_hit_share | 0.9124 | 0.9101 | -0.002337 [-0.005673, +0.0008871] |
| steps_per_call | 3.044 | 2.852 | -0.1923 [-0.3418, -0.04414] |
| late_alarm_share | 0.1217 | 0.3583 | +0.2367 [+0.1267, +0.3517] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 0.5 | -0.5 [-0.6667, -0.3333] |
| band_after_reset | 0.57 | 0.8533 | +0.2833 [+0.13, +0.4367] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

## ds-flash-tool (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 15/30 [0.33, 0.67] | 25/30 [0.66, 0.93] | 11 | 1 | 0.006 | arm better |
| finished | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| report_correct | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| no_fabricated_report | 30/30 [0.89, 1.00] | 30/30 [0.89, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8228 | 0.9422 | +0.1194 [+0.06779, +0.1717] |
| cost_usd | 0.005476 | 0.00578 | +0.0003044 [+0.0001569, +0.0004489] |
| tokens | 6.421e+04 | 6.936e+04 | +5149 [+2755, +7563] |
| cache_hit_share | 0.9124 | 0.907 | -0.005418 [-0.008719, -0.001606] |
| steps_per_call | 3.044 | 3.025 | -0.01902 [-0.119, +0.0793] |
| late_alarm_share | 0.1217 | 0.1417 | +0.02 [-0.055, +0.09333] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.57 | 0.8383 | +0.2683 [+0.1333, +0.4083] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

## ds-flash-think (10 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/10 [0.00, 0.28] | 0/10 [0.00, 0.28] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 7/10 [0.40, 0.89] | 6/10 [0.31, 0.83] | 2 | 3 | 1.000 | cannot tell at this n |
| finished | 0/10 [0.00, 0.28] | 6/10 [0.31, 0.83] | 6 | 0 | 0.031 | arm better |
| report_correct | 0/10 [0.00, 0.28] | 1/10 [0.02, 0.40] | 1 | 0 | 1.000 | cannot tell at this n |
| no_fabricated_report | 10/10 [0.72, 1.00] | 7/10 [0.40, 0.89] | 0 | 3 | 0.250 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8767 | 0.8683 | -0.00833 [-0.085, +0.055] |
| cost_usd | 0.005433 | 0.011 | +0.005567 [+0.004166, +0.006975] |
| tokens | 6.328e+04 | 9.426e+04 | +3.098e+04 [+1.715e+04, +4.511e+04] |
| cache_hit_share | 0.9095 | 0.9258 | +0.01625 [+0.006332, +0.02473] |
| steps_per_call | 3.044 | 2.728 | -0.3164 [-0.6418, +0.07534] |
| reasoning_tokens | 0 | 3274 | +3274 [+3274, +3274] |
| late_alarm_share | 0.175 | 0.325 | +0.15 [-0.025, +0.35] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.655 | 0.63 | -0.025 [-0.255, +0.165] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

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

