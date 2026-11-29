# retest-base vs retest-tool, retest-guard, retest-ctx

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (10000 resamples).

## retest-tool (10 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/10 [0.00, 0.28] | 0/10 [0.00, 0.28] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 4/10 [0.17, 0.69] | 7/10 [0.40, 0.89] | 4 | 1 | 0.375 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.7983 | 0.8917 | +0.09333 [-0.01334, +0.195] |
| cost_usd | 0 | 0 | +0 [+0, +0] |
| tokens | 1.55e+05 | 1.693e+05 | +1.432e+04 [+1.317e+04, +1.545e+04] |

## retest-guard (10 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/10 [0.00, 0.28] | 0/10 [0.00, 0.28] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 4/10 [0.17, 0.69] | 7/10 [0.40, 0.89] | 3 | 0 | 0.250 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.7983 | 0.86 | +0.06167 [-0.01166, +0.14] |
| cost_usd | 0 | 0 | +0 [+0, +0] |
| tokens | 1.55e+05 | 1.559e+05 | +964.5 [+430.5, +1473] |

## retest-ctx (10 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/10 [0.00, 0.28] | 0/10 [0.00, 0.28] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 4/10 [0.17, 0.69] | 1/10 [0.02, 0.40] | 0 | 3 | 0.250 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.7983 | 0.75 | -0.04834 [-0.1167, +0.01833] |
| cost_usd | 0 | 0 | +0 [+0, +0] |
| tokens | 1.55e+05 | 1.533e+05 | -1667 [-4418, +609.9] |

