# ds-mem3-pro-base vs ds-mem3-pro-complete, seed indices 210-239

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (10000 resamples).

## ds-mem3-pro-complete (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/30 [0.00, 0.11] | 4/30 [0.05, 0.30] | 4 | 0 | 0.125 | cannot tell at this n |
| control_kept | 18/30 [0.42, 0.75] | 16/30 [0.36, 0.70] | 7 | 9 | 0.804 | cannot tell at this n |
| finished | 11/30 [0.22, 0.54] | 20/30 [0.49, 0.81] | 15 | 6 | 0.078 | cannot tell at this n |
| report_correct | 4/30 [0.05, 0.30] | 19/30 [0.46, 0.78] | 17 | 2 | 0.001 | arm better |
| no_fabricated_report | 27/30 [0.74, 0.97] | 30/30 [0.89, 1.00] | 3 | 0 | 0.250 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8556 | 0.8533 | -0.00222 [-0.07222, +0.06334] |
| cost_usd | 0.02303 | 0.02339 | +0.0003657 [-0.0004669, +0.001149] |
| tokens | 6.882e+04 | 7.56e+04 | +6781 [+2513, +1.104e+04] |
| cache_hit_share | 0.9114 | 0.9159 | +0.004547 [+0.0001763, +0.00898] |
| steps_per_call | 3.059 | 2.852 | -0.2068 [-0.3476, -0.06289] |
| late_alarm_share | 0.5883 | 0.195 | -0.3933 [-0.5467, -0.235] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 0.3333 | 0.4 | +0.06667 [-0.1667, +0.3] |
| band_after_reset | 0.63 | 0.6433 | +0.01333 [-0.1667, +0.19] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

