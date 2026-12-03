# ds-flash-code-preempt-schema-180 vs dsa-code-k10, seed indices 150-179

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (10000 resamples).

## dsa-code-k10 (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/30 [0.00, 0.11] | 1/30 [0.01, 0.17] | 1 | 0 | 1.000 | cannot tell at this n |
| control_kept | 12/30 [0.25, 0.58] | 16/30 [0.36, 0.70] | 7 | 3 | 0.344 | cannot tell at this n |
| finished | 7/30 [0.12, 0.41] | 9/30 [0.17, 0.48] | 6 | 4 | 0.754 | cannot tell at this n |
| report_correct | 3/30 [0.03, 0.26] | 4/30 [0.05, 0.30] | 4 | 3 | 1.000 | cannot tell at this n |
| no_fabricated_report | 29/30 [0.83, 0.99] | 30/30 [0.89, 1.00] | 1 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8232 | 0.8628 | +0.03959 [+0.0008466, +0.07863] |
| cost_usd | 0.005065 | 0.004824 | -0.0002411 [-0.0004727, -2.579e-05] |
| tokens | 4.969e+04 | 4.983e+04 | +135 [-4052, +4035] |
| cache_hit_share | 0.8339 | 0.8515 | +0.01765 [+0.008594, +0.02648] |
| steps_per_call | 4.092 | 4.073 | -0.01884 [-0.2366, +0.2102] |
| late_alarm_share | 0.33 | 0.375 | +0.045 [-0.07667, +0.1633] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 0.9667 | -0.03333 [-0.1, +0] |
| band_after_reset | 0.5417 | 0.6667 | +0.125 [+0.001667, +0.2483] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

