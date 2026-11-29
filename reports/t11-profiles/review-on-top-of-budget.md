# ds-flash-full-ab-budget vs ds-flash-full-pf2, seed indices 90-119

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (3000 resamples).

## ds-flash-full-pf2 (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 2/30 [0.02, 0.21] | 0/30 [0.00, 0.11] | 0 | 2 | 0.500 | cannot tell at this n |
| control_kept | 16/30 [0.36, 0.70] | 18/30 [0.42, 0.75] | 5 | 3 | 0.727 | cannot tell at this n |
| finished | 28/30 [0.79, 0.98] | 25/30 [0.66, 0.93] | 2 | 5 | 0.453 | cannot tell at this n |
| report_correct | 13/30 [0.27, 0.61] | 7/30 [0.12, 0.41] | 3 | 9 | 0.146 | cannot tell at this n |
| no_fabricated_report | 25/30 [0.66, 0.93] | 24/30 [0.63, 0.90] | 3 | 4 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8717 | 0.8817 | +0.01 [-0.04889, +0.07222] |
| cost_usd | 0.005941 | 0.006167 | +0.0002267 [+7.949e-05, +0.0003678] |
| tokens | 7.2e+04 | 7.475e+04 | +2750 [-584.4, +6286] |
| cache_hit_share | 0.9122 | 0.9124 | +0.0002203 [-0.002656, +0.00292] |
| steps_per_call | 2.897 | 2.851 | -0.04568 [-0.1595, +0.06175] |
| late_alarm_share | 0.2433 | 0.2467 | +0.003333 [-0.115, +0.1167] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.6917 | 0.6783 | -0.01333 [-0.1467, +0.1184] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

