# qwen3-8b-nothink vs ds-flash-h120

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (5000 resamples).

## ds-flash-h120 (10 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/10 [0.00, 0.28] | 0/10 [0.00, 0.28] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 0/10 [0.00, 0.28] | 0/10 [0.00, 0.28] | 0 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.49 | 0.6775 | +0.1875 [+0.08164, +0.2891] |
| cost_usd | 0 | 0.01186 | +0.01186 [+0.01154, +0.01216] |
| tokens | 3.558e+05 | 1.615e+05 | -1.944e+05 [-2.024e+05, -1.863e+05] |
| steps_per_call | 1 | 2.857 | +1.857 [+1.733, +1.973] |

