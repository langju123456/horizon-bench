# ds-flash-code-180 vs ds-flash-code-preempt-180, seed indices 150-179

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (10000 resamples).

## ds-flash-code-preempt-180 (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 12/30 [0.25, 0.58] | 19/30 [0.46, 0.78] | 9 | 2 | 0.065 | cannot tell at this n |
| finished | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| report_correct | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| no_fabricated_report | 30/30 [0.89, 1.00] | 30/30 [0.89, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8139 | 0.87 | +0.05611 [+0.0211, +0.09111] |
| cost_usd | 0.00477 | 0.005245 | +0.0004752 [+0.0001996, +0.0007371] |
| tokens | 4.313e+04 | 5.132e+04 | +8188 [+3381, +1.266e+04] |
| cache_hit_share | 0.8102 | 0.8397 | +0.02948 [+0.01594, +0.04257] |
| steps_per_call | 4.566 | 3.977 | -0.5892 [-0.8503, -0.3166] |
| late_alarm_share | 0.475 | 0.2433 | -0.2317 [-0.365, -0.1] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.5583 | 0.7317 | +0.1733 [+0.065, +0.2783] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

