# ds-flash-deadline vs ds-flash-one-deadline, seed indices 0-29

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (5000 resamples).

## ds-flash-one-deadline (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 2/30 [0.02, 0.21] | 1/30 [0.01, 0.17] | 1 | 2 | 1.000 | cannot tell at this n |
| control_kept | 13/30 [0.27, 0.61] | 7/30 [0.12, 0.41] | 4 | 10 | 0.180 | cannot tell at this n |
| finished | 11/30 [0.22, 0.54] | 25/30 [0.66, 0.93] | 14 | 0 | 0.000 | arm better |
| report_correct | 5/30 [0.07, 0.34] | 11/30 [0.22, 0.54] | 8 | 2 | 0.109 | cannot tell at this n |
| no_fabricated_report | 27/30 [0.74, 0.97] | 25/30 [0.66, 0.93] | 1 | 3 | 0.625 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8233 | 0.9094 | +0.08612 [+0.0339, +0.1411] |
| cost_usd | 0.005419 | 0.009968 | +0.004549 [+0.004393, +0.004688] |
| tokens | 6.163e+04 | 2.285e+05 | +1.668e+05 [+1.631e+05, +1.7e+05] |
| cache_hit_share | 0.9111 | 0.9452 | +0.03407 [+0.03057, +0.03736] |
| steps_per_call | 3.139 | 1 | -2.139 [-2.279, -1.994] |
| reasoning_tokens | 0 | 0 | +0 [+0, +0] |
| late_alarm_share | 0.1133 | 0.3083 | +0.195 [+0.07833, +0.3167] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.5533 | 0.765 | +0.2117 [+0.08, +0.3483] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

