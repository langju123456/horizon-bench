# retest-base vs ds-flash-h60, ds-pro-h60, ds-flash-think

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (5000 resamples).

## ds-flash-h60 (10 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/10 [0.00, 0.28] | 0/10 [0.00, 0.28] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 4/10 [0.17, 0.69] | 7/10 [0.40, 0.89] | 5 | 2 | 0.453 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.7983 | 0.8767 | +0.07834 [-0.03166, +0.1867] |
| cost_usd | 0 | 0.005433 | +0.005433 [+0.005303, +0.005565] |
| tokens | 1.55e+05 | 6.328e+04 | -9.169e+04 [-9.512e+04, -8.816e+04] |
| steps_per_call | 1 | 3.044 | +2.044 [+1.923, +2.17] |

## ds-pro-h60 (10 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/10 [0.00, 0.28] | 0/10 [0.00, 0.28] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 4/10 [0.17, 0.69] | 0/10 [0.00, 0.28] | 0 | 4 | 0.125 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.7983 | 0.7333 | -0.065 [-0.1417, +0.01001] |
| cost_usd | 0 | 0.02006 | +0.02006 [+0.01928, +0.02097] |
| tokens | 1.55e+05 | 5.724e+04 | -9.773e+04 [-1.018e+05, -9.303e+04] |
| steps_per_call | 1 | 3.34 | +2.34 [+2.157, +2.496] |

## ds-flash-think (10 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/10 [0.00, 0.28] | 0/10 [0.00, 0.28] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 4/10 [0.17, 0.69] | 6/10 [0.31, 0.83] | 4 | 2 | 0.688 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.7983 | 0.8683 | +0.07001 [-0.04666, +0.19] |
| cost_usd | 0 | 0.011 | +0.011 [+0.00958, +0.01242] |
| tokens | 1.55e+05 | 9.426e+04 | -6.071e+04 [-7.562e+04, -4.428e+04] |
| steps_per_call | 1 | 2.728 | +1.728 [+1.386, +2.093] |

