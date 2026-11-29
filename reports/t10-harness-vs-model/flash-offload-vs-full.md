# ds-flash-full vs ds-flash-full-offload, seed indices 0-29

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (5000 resamples).

## ds-flash-full-offload (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 1/30 [0.01, 0.17] | 2/30 [0.02, 0.21] | 1 | 0 | 1.000 | cannot tell at this n |
| control_kept | 26/30 [0.70, 0.95] | 29/30 [0.83, 0.99] | 4 | 1 | 0.375 | cannot tell at this n |
| finished | 7/30 [0.12, 0.41] | 22/30 [0.56, 0.86] | 15 | 0 | 0.000 | arm better |
| report_correct | 1/30 [0.01, 0.17] | 4/30 [0.05, 0.30] | 3 | 0 | 0.250 | cannot tell at this n |
| no_fabricated_report | 29/30 [0.83, 0.99] | 25/30 [0.66, 0.93] | 0 | 4 | 0.125 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.9517 | 0.9878 | +0.03612 [+0.001673, +0.07001] |
| cost_usd | 0.005926 | 0.005808 | -0.0001175 [-0.0002657, +2.655e-05] |
| tokens | 7.4e+04 | 6.356e+04 | -1.044e+04 [-1.457e+04, -6288] |
| cache_hit_share | 0.9126 | 0.902 | -0.01058 [-0.01438, -0.006627] |
| steps_per_call | 2.9 | 3.519 | +0.6185 [+0.4773, +0.7582] |
| late_alarm_share | 0.1667 | 0.08333 | -0.08333 [-0.175, +0] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.8583 | 0.9633 | +0.105 [+0.001667, +0.205] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

