# ds-flash-full-180 vs ds-flash-code-180, seed indices 150-179

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (3000 resamples).

## ds-flash-code-180 (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 2/30 [0.02, 0.21] | 0/30 [0.00, 0.11] | 0 | 2 | 0.500 | cannot tell at this n |
| control_kept | 15/30 [0.33, 0.67] | 12/30 [0.25, 0.58] | 4 | 7 | 0.549 | cannot tell at this n |
| finished | 10/30 [0.19, 0.51] | 0/30 [0.00, 0.11] | 0 | 10 | 0.002 | arm worse |
| report_correct | 4/30 [0.05, 0.30] | 0/30 [0.00, 0.11] | 0 | 4 | 0.125 | cannot tell at this n |
| no_fabricated_report | 26/30 [0.70, 0.95] | 30/30 [0.89, 1.00] | 4 | 0 | 0.125 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8589 | 0.8139 | -0.045 [-0.08388, -0.004993] |
| cost_usd | 0.005995 | 0.00477 | -0.001226 [-0.001434, -0.0009722] |
| tokens | 7.221e+04 | 4.313e+04 | -2.907e+04 [-3.261e+04, -2.504e+04] |
| cache_hit_share | 0.9074 | 0.8102 | -0.09715 [-0.1062, -0.08702] |
| steps_per_call | 2.951 | 4.566 | +1.615 [+1.434, +1.777] |
| reasoning_tokens | 0 | 0 | +0 [+0, +0] |
| late_alarm_share | 0.1533 | 0.475 | +0.3217 [+0.1767, +0.46] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.6533 | 0.5583 | -0.095 [-0.2183, +0.03] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

