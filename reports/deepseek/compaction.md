# ds-flash-keep24 vs ds-flash-summary

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (5000 resamples).

## ds-flash-summary (8 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/8 [0.00, 0.32] | 0/8 [0.00, 0.32] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 2/8 [0.07, 0.59] | 1/8 [0.02, 0.47] | 0 | 1 | 1.000 | cannot tell at this n |
| finished | 2/8 [0.07, 0.59] | 3/8 [0.14, 0.69] | 1 | 0 | 1.000 | cannot tell at this n |
| report_correct | 0/8 [0.00, 0.32] | 0/8 [0.00, 0.32] | 0 | 0 | 1.000 | cannot tell at this n |
| no_fabricated_report | 8/8 [0.68, 1.00] | 7/8 [0.53, 0.98] | 0 | 1 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.7719 | 0.7221 | -0.04981 [-0.1875, +0.07311] |
| cost_usd | 0.01592 | 0.02922 | +0.01331 [+0.009928, +0.01567] |
| tokens | 1.396e+05 | 1.555e+05 | +1.587e+04 [+2194, +2.607e+04] |
| cache_hit_share | 0.8041 | 0.6703 | -0.1338 [-0.1508, -0.1202] |
| steps_per_call | 2.871 | 2.23 | -0.6415 [-0.749, -0.5291] |
| late_alarm_share | 0.309 | 0.3316 | +0.02257 [-0.09375, +0.1562] |
| todo_steps | 0 | 0 | +0 [+0, +0] |

