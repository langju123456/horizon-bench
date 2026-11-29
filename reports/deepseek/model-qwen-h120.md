# qwen3-8b-nothink vs ds-flash-h120

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (5000 resamples).

## ds-flash-h120 (9 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/9 [0.00, 0.30] | 0/9 [0.00, 0.30] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 0/9 [0.00, 0.30] | 0/9 [0.00, 0.30] | 0 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.4972 | 0.6815 | +0.1842 [+0.0657, +0.3] |
| cost_usd | 0 | 0.01195 | +0.01195 [+0.01166, +0.01224] |
| tokens | 3.562e+05 | 1.637e+05 | -1.925e+05 [-2.004e+05, -1.847e+05] |
| steps_per_call | 1 | 2.833 | +1.833 [+1.71, +1.955] |

