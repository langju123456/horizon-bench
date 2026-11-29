# ds-flash-h60 vs ds-flash-guard, ds-flash-think, ds-pro-h60

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (5000 resamples).

## ds-flash-guard (11 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/11 [0.00, 0.26] | 0/11 [0.00, 0.26] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 8/11 [0.43, 0.90] | 10/11 [0.62, 0.98] | 3 | 1 | 0.625 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8879 | 0.9515 | +0.06364 [-0.01211, +0.1333] |
| cost_usd | 0.005429 | 0.005308 | -0.0001205 [-0.0002661, +3.546e-05] |
| tokens | 6.275e+04 | 6.665e+04 | +3892 [-89.1, +8191] |
| cache_hit_share | 0.9098 | 0.9057 | -0.004053 [-0.009629, +0.001786] |
| steps_per_call | 3.07 | 2.945 | -0.1248 [-0.3014, +0.07488] |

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

## ds-pro-h60 (10 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/10 [0.00, 0.28] | 0/10 [0.00, 0.28] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 7/10 [0.40, 0.89] | 0/10 [0.00, 0.28] | 0 | 7 | 0.016 | arm worse |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8767 | 0.7333 | -0.1433 [-0.2233, -0.06501] |
| cost_usd | 0.005433 | 0.02006 | +0.01462 [+0.01381, +0.01557] |
| tokens | 6.328e+04 | 5.724e+04 | -6042 [-1.157e+04, +334.5] |
| cache_hit_share | 0.9095 | 0.9117 | +0.002111 [-0.004596, +0.009383] |
| steps_per_call | 3.044 | 3.34 | +0.296 [+0.02789, +0.5218] |

