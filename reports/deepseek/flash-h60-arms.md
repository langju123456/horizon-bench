# ds-flash-h60 vs ds-flash-think

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (5000 resamples).

## ds-flash-think (10 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/10 [0.00, 0.28] | 0/10 [0.00, 0.28] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 7/10 [0.40, 0.89] | 6/10 [0.31, 0.83] | 2 | 3 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8767 | 0.8683 | -0.00833 [-0.085, +0.055] |
| cost_usd | 0.005433 | 0.011 | +0.005567 [+0.004166, +0.006975] |
| tokens | 6.328e+04 | 9.426e+04 | +3.098e+04 [+1.715e+04, +4.511e+04] |
| cache_hit_share | 0.9095 | 0.9258 | +0.01625 [+0.006332, +0.02473] |
| steps_per_call | 3.044 | 2.728 | -0.3164 [-0.6418, +0.07534] |
| reasoning_tokens | 0 | 3274 | +3274 [+3274, +3274] |

