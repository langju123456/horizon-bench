# ds-mem3-base vs ds-mem3-complete, seed indices 210-239

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (10000 resamples).

## ds-mem3-complete (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 2/30 [0.02, 0.21] | 9/30 [0.17, 0.48] | 8 | 1 | 0.039 | arm better |
| control_kept | 19/30 [0.46, 0.78] | 20/30 [0.49, 0.81] | 6 | 5 | 1.000 | cannot tell at this n |
| finished | 27/30 [0.74, 0.97] | 28/30 [0.79, 0.98] | 3 | 2 | 1.000 | cannot tell at this n |
| report_correct | 10/30 [0.19, 0.51] | 25/30 [0.66, 0.93] | 16 | 1 | 0.000 | arm better |
| no_fabricated_report | 24/30 [0.63, 0.90] | 28/30 [0.79, 0.98] | 5 | 1 | 0.219 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8867 | 0.9044 | +0.01778 [-0.03223, +0.07222] |
| cost_usd | 0.006087 | 0.005889 | -0.0001979 [-0.0003569, -3.717e-05] |
| tokens | 7.399e+04 | 7.097e+04 | -3021 [-6430, +356.9] |
| cache_hit_share | 0.9103 | 0.9061 | -0.004215 [-0.007678, -0.0005705] |
| steps_per_call | 2.821 | 2.965 | +0.1438 [+0.03254, +0.2553] |
| reasoning_tokens | 0 | 0 | +0 [+0, +0] |
| late_alarm_share | 0.1317 | 0.09167 | -0.04 [-0.1083, +0.025] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.7433 | 0.765 | +0.02167 [-0.09833, +0.15] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

