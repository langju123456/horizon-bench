# ds-flash-full-offload vs ds-pro-full-offload

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (5000 resamples).

## ds-pro-full-offload (3 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/3 [0.00, 0.56] | 0/3 [0.00, 0.56] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 3/3 [0.44, 1.00] | 3/3 [0.44, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |
| finished | 2/3 [0.21, 0.94] | 3/3 [0.44, 1.00] | 1 | 0 | 1.000 | cannot tell at this n |
| report_correct | 1/3 [0.06, 0.79] | 1/3 [0.06, 0.79] | 0 | 0 | 1.000 | cannot tell at this n |
| no_fabricated_report | 3/3 [0.44, 1.00] | 3/3 [0.44, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 1 | 1 | +0 [+0, +0] |
| cost_usd | 0.005985 | 0.02167 | +0.01569 [+0.01424, +0.01802] |
| tokens | 6.065e+04 | 5.98e+04 | -853 [-1710, +53] |
| cache_hit_share | 0.891 | 0.8984 | +0.007407 [-0.0008888, +0.01567] |
| steps_per_call | 3.676 | 3.627 | -0.04902 [-0.3382, +0.25] |
| late_alarm_share | 0.25 | 0.6667 | +0.4167 [+0.25, +0.75] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 0.6667 | -0.3333 [-1, +0] |
| band_after_reset | 1 | 1 | +0 [+0, +0] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

