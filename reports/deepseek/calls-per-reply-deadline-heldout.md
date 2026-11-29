# ds-flash-deadline vs ds-flash-one-deadline, seed indices 30-59

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (5000 resamples).

## ds-flash-one-deadline (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 1/30 [0.01, 0.17] | 0/30 [0.00, 0.11] | 0 | 1 | 1.000 | cannot tell at this n |
| control_kept | 13/30 [0.27, 0.61] | 8/30 [0.14, 0.44] | 3 | 8 | 0.227 | cannot tell at this n |
| finished | 13/30 [0.27, 0.61] | 26/30 [0.70, 0.95] | 15 | 2 | 0.002 | arm better |
| report_correct | 4/30 [0.05, 0.30] | 8/30 [0.14, 0.44] | 7 | 3 | 0.344 | cannot tell at this n |
| no_fabricated_report | 25/30 [0.66, 0.93] | 21/30 [0.52, 0.83] | 3 | 7 | 0.344 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8328 | 0.8739 | +0.04111 [-0.004443, +0.08722] |
| cost_usd | 0.005578 | 0.009936 | +0.004358 [+0.004153, +0.004577] |
| tokens | 6.421e+04 | 2.278e+05 | +1.636e+05 [+1.593e+05, +1.68e+05] |
| cache_hit_share | 0.9105 | 0.9457 | +0.0352 [+0.03151, +0.0392] |
| steps_per_call | 3.047 | 1 | -2.047 [-2.199, -1.903] |
| reasoning_tokens | 0 | 0 | +0 [+0, +0] |
| late_alarm_share | 0.1733 | 0.3333 | +0.16 [+0.04329, +0.2833] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.6217 | 0.695 | +0.07333 [-0.05333, +0.2017] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

