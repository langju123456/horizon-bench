# ds-flash-full-180 vs ds-flash-code-preempt-schema-180, seed indices 150-179

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (10000 resamples).

## ds-flash-code-preempt-schema-180 (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 2/30 [0.02, 0.21] | 0/30 [0.00, 0.11] | 0 | 2 | 0.500 | cannot tell at this n |
| control_kept | 15/30 [0.33, 0.67] | 12/30 [0.25, 0.58] | 4 | 7 | 0.549 | cannot tell at this n |
| finished | 10/30 [0.19, 0.51] | 7/30 [0.12, 0.41] | 5 | 8 | 0.581 | cannot tell at this n |
| report_correct | 4/30 [0.05, 0.30] | 3/30 [0.03, 0.26] | 3 | 4 | 1.000 | cannot tell at this n |
| no_fabricated_report | 26/30 [0.70, 0.95] | 29/30 [0.83, 0.99] | 4 | 1 | 0.375 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8589 | 0.8232 | -0.03571 [-0.07961, +0.00999] |
| cost_usd | 0.005995 | 0.005065 | -0.00093 [-0.00116, -0.0006941] |
| tokens | 7.221e+04 | 4.969e+04 | -2.251e+04 [-2.724e+04, -1.755e+04] |
| cache_hit_share | 0.9074 | 0.8339 | -0.07352 [-0.08111, -0.0661] |
| steps_per_call | 2.951 | 4.092 | +1.141 [+0.948, +1.33] |
| late_alarm_share | 0.1533 | 0.33 | +0.1767 [+0.05667, +0.2933] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.6533 | 0.5417 | -0.1117 [-0.235, +0.015] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

