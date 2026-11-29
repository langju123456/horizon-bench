# ds-flash-h60 vs ds-flash-one, ds-flash-one-deadline, seed indices 0-29

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (5000 resamples).

## ds-flash-one (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 15/30 [0.33, 0.67] | 7/30 [0.12, 0.41] | 1 | 9 | 0.021 | arm worse |
| finished | 0/30 [0.00, 0.11] | 2/30 [0.02, 0.21] | 2 | 0 | 0.500 | cannot tell at this n |
| report_correct | 0/30 [0.00, 0.11] | 2/30 [0.02, 0.21] | 2 | 0 | 0.500 | cannot tell at this n |
| no_fabricated_report | 30/30 [0.89, 1.00] | 30/30 [0.89, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8228 | 0.8806 | +0.05778 [+0.005, +0.1128] |
| cost_usd | 0.005476 | 0.009847 | +0.00437 [+0.004211, +0.004526] |
| tokens | 6.421e+04 | 2.295e+05 | +1.653e+05 [+1.627e+05, +1.679e+05] |
| cache_hit_share | 0.9124 | 0.9455 | +0.03303 [+0.02996, +0.03637] |
| steps_per_call | 3.044 | 1 | -2.044 [-2.157, -1.936] |
| late_alarm_share | 0.1217 | 0.355 | +0.2333 [+0.1167, +0.3517] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.57 | 0.7133 | +0.1433 [+0.006667, +0.2883] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

## ds-flash-one-deadline (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/30 [0.00, 0.11] | 1/30 [0.01, 0.17] | 1 | 0 | 1.000 | cannot tell at this n |
| control_kept | 15/30 [0.33, 0.67] | 7/30 [0.12, 0.41] | 3 | 11 | 0.057 | cannot tell at this n |
| finished | 0/30 [0.00, 0.11] | 25/30 [0.66, 0.93] | 25 | 0 | 0.000 | arm better |
| report_correct | 0/30 [0.00, 0.11] | 11/30 [0.22, 0.54] | 11 | 0 | 0.001 | arm better |
| no_fabricated_report | 30/30 [0.89, 1.00] | 25/30 [0.66, 0.93] | 0 | 5 | 0.062 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8228 | 0.9094 | +0.08668 [+0.03835, +0.1394] |
| cost_usd | 0.005476 | 0.009968 | +0.004491 [+0.004371, +0.00462] |
| tokens | 6.421e+04 | 2.285e+05 | +1.642e+05 [+1.617e+05, +1.668e+05] |
| cache_hit_share | 0.9124 | 0.9452 | +0.03278 [+0.02947, +0.03638] |
| steps_per_call | 3.044 | 1 | -2.044 [-2.157, -1.936] |
| reasoning_tokens | 0 | 0 | +0 [+0, +0] |
| late_alarm_share | 0.1217 | 0.3083 | +0.1867 [+0.055, +0.3117] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.57 | 0.765 | +0.195 [+0.07, +0.3367] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

