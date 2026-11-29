# ds-flash-h120 vs ds-flash-keep24

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (5000 resamples).

## ds-flash-keep24 (9 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/9 [0.00, 0.30] | 0/9 [0.00, 0.30] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 0/9 [0.00, 0.30] | 2/9 [0.06, 0.55] | 2 | 0 | 0.500 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.6815 | 0.7546 | +0.07317 [+0.002811, +0.1361] |
| cost_usd | 0.01195 | 0.01575 | +0.003802 [+0.003016, +0.004672] |
| tokens | 1.637e+05 | 1.385e+05 | -2.528e+04 [-3.761e+04, -1.342e+04] |
| cache_hit_share | 0.9271 | 0.8053 | -0.1219 [-0.1315, -0.113] |
| steps_per_call | 2.833 | 2.886 | +0.05266 [-0.1214, +0.2222] |
| reasoning_tokens | 0 | 0 | +0 [+0, +0] |

