# ds-flash-h120 vs ds-flash-keep24, ds-flash-keep8

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (5000 resamples).

## ds-flash-keep24 (10 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/10 [0.00, 0.28] | 0/10 [0.00, 0.28] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 0/10 [0.00, 0.28] | 2/10 [0.06, 0.51] | 2 | 0 | 0.500 | cannot tell at this n |
| finished | 0/10 [0.00, 0.28] | 2/10 [0.06, 0.51] | 2 | 0 | 0.500 | cannot tell at this n |
| report_correct | 0/10 [0.00, 0.28] | 0/10 [0.00, 0.28] | 0 | 0 | 1.000 | cannot tell at this n |
| no_fabricated_report | 10/10 [0.72, 1.00] | 10/10 [0.72, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.6775 | 0.745 | +0.06751 [+0.00336, +0.1284] |
| cost_usd | 0.01186 | 0.01569 | +0.003829 [+0.003117, +0.004581] |
| tokens | 1.615e+05 | 1.369e+05 | -2.457e+04 [-3.56e+04, -1.408e+04] |
| cache_hit_share | 0.9266 | 0.8039 | -0.1226 [-0.1313, -0.1143] |
| steps_per_call | 2.857 | 2.93 | +0.07303 [-0.09001, +0.2263] |
| reasoning_tokens | 0 | 0 | +0 [+0, +0] |
| late_alarm_share | 0.3097 | 0.3403 | +0.03056 [-0.08889, +0.1472] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.475 | 0.625 | +0.15 [+0.0275, +0.275] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

## ds-flash-keep8 (10 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/10 [0.00, 0.28] | 0/10 [0.00, 0.28] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 0/10 [0.00, 0.28] | 4/10 [0.17, 0.69] | 4 | 0 | 0.125 | cannot tell at this n |
| finished | 0/10 [0.00, 0.28] | 1/10 [0.02, 0.40] | 1 | 0 | 1.000 | cannot tell at this n |
| report_correct | 0/10 [0.00, 0.28] | 0/10 [0.00, 0.28] | 0 | 0 | 1.000 | cannot tell at this n |
| no_fabricated_report | 10/10 [0.72, 1.00] | 9/10 [0.60, 0.98] | 0 | 1 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.6775 | 0.7371 | +0.05963 [-0.06622, +0.1734] |
| cost_usd | 0.01186 | 0.01246 | +0.0005981 [-0.0004074, +0.001507] |
| tokens | 1.615e+05 | 1.324e+05 | -2.91e+04 [-4.395e+04, -1.595e+04] |
| cache_hit_share | 0.9266 | 0.8783 | -0.04829 [-0.05449, -0.04229] |
| steps_per_call | 2.857 | 2.678 | -0.1796 [-0.3458, -0.01897] |
| reasoning_tokens | 0 | 0 | +0 [+0, +0] |
| late_alarm_share | 0.3097 | 0.1714 | -0.1383 [-0.2668, -0.004986] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.475 | 0.6233 | +0.1483 [-0.06423, +0.315] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

