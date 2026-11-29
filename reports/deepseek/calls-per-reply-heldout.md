# ds-flash-h60 vs ds-flash-one, ds-flash-one-deadline, seed indices 30-59

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (5000 resamples).

## ds-flash-one (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 13/30 [0.27, 0.61] | 5/30 [0.07, 0.34] | 2 | 10 | 0.039 | arm worse |
| finished | 0/30 [0.00, 0.11] | 1/30 [0.01, 0.17] | 1 | 0 | 1.000 | cannot tell at this n |
| report_correct | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| no_fabricated_report | 30/30 [0.89, 1.00] | 29/30 [0.83, 0.99] | 0 | 1 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8383 | 0.8356 | -0.00278 [-0.05667, +0.05279] |
| cost_usd | 0.005675 | 0.009942 | +0.004267 [+0.004088, +0.004435] |
| tokens | 6.934e+04 | 2.305e+05 | +1.612e+05 [+1.58e+05, +1.645e+05] |
| cache_hit_share | 0.9176 | 0.9457 | +0.02806 [+0.02549, +0.03099] |
| steps_per_call | 2.863 | 1 | -1.863 [-1.981, -1.757] |
| late_alarm_share | 0.1283 | 0.35 | +0.2217 [+0.13, +0.3133] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.67 | 0.6167 | -0.05333 [-0.1833, +0.07171] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

## ds-flash-one-deadline (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 13/30 [0.27, 0.61] | 8/30 [0.14, 0.44] | 4 | 9 | 0.267 | cannot tell at this n |
| finished | 0/30 [0.00, 0.11] | 26/30 [0.70, 0.95] | 26 | 0 | 0.000 | arm better |
| report_correct | 0/30 [0.00, 0.11] | 8/30 [0.14, 0.44] | 8 | 0 | 0.008 | arm better |
| no_fabricated_report | 30/30 [0.89, 1.00] | 21/30 [0.52, 0.83] | 0 | 9 | 0.004 | arm worse |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8383 | 0.8739 | +0.03556 [-0.01278, +0.08501] |
| cost_usd | 0.005675 | 0.009936 | +0.004261 [+0.004097, +0.004419] |
| tokens | 6.934e+04 | 2.278e+05 | +1.585e+05 [+1.551e+05, +1.618e+05] |
| cache_hit_share | 0.9176 | 0.9457 | +0.0281 [+0.02554, +0.03095] |
| steps_per_call | 2.863 | 1 | -1.863 [-1.981, -1.757] |
| reasoning_tokens | 0 | 0 | +0 [+0, +0] |
| late_alarm_share | 0.1283 | 0.3333 | +0.205 [+0.1117, +0.3083] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.67 | 0.695 | +0.025 [-0.08333, +0.1283] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

