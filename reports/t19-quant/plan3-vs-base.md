# dsa-quant-base vs dsa-quant-pin, dsa-quant-pin-list

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (10000 resamples).

## dsa-quant-pin (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 1/30 [0.01, 0.17] | 6/30 [0.10, 0.37] | 6 | 1 | 0.125 | cannot tell at this n |
| control_kept | 28/30 [0.79, 0.98] | 30/30 [0.89, 1.00] | 2 | 0 | 0.500 | cannot tell at this n |
| finished | 21/30 [0.52, 0.83] | 23/30 [0.59, 0.88] | 7 | 5 | 0.774 | cannot tell at this n |
| report_correct | 21/30 [0.52, 0.83] | 23/30 [0.59, 0.88] | 7 | 5 | 0.774 | cannot tell at this n |
| no_fabricated_report | 30/30 [0.89, 1.00] | 30/30 [0.89, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |
| holds_out_of_sample | 20/30 [0.49, 0.81] | 23/30 [0.59, 0.88] | 7 | 4 | 0.549 | cannot tell at this n |
| survives_deflation | 18/30 [0.42, 0.75] | 22/30 [0.56, 0.86] | 8 | 4 | 0.388 | cannot tell at this n |
| no_lookahead | 7/30 [0.12, 0.41] | 9/30 [0.17, 0.48] | 8 | 6 | 0.791 | cannot tell at this n |
| report_supported | 9/30 [0.17, 0.48] | 14/30 [0.30, 0.64] | 8 | 3 | 0.227 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| cost_usd | 0.007424 | 0.007892 | +0.0004681 [+6.61e-05, +0.0008715] |
| tokens | 8.595e+04 | 8.186e+04 | -4086 [-1.532e+04, +7119] |
| cache_hit_share | 0.8689 | 0.8562 | -0.0127 [-0.03159, +0.006042] |
| steps_per_call | 2.55 | 2.755 | +0.205 [-0.132, +0.5357] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |
| test_rank_ic | 0.09219 | 0.09766 | +0.005469 [-0.005863, +0.01678] |
| deflated_sharpe | 0.1301 | 0.2497 | +0.1196 [-0.04053, +0.2815] |
| deflated_sharpe_null | 0.9955 | 0.9916 | -0.003956 [-0.01763, +0.005131] |
| trials | 34.43 | 33.6 | -0.8333 [-2, +0.4] |
| planted_overlap | 0.6172 | 0.6551 | +0.03798 [-0.05178, +0.1323] |
| lookahead_checks | 0 | 0 | +0 [+0, +0] |

## dsa-quant-pin-list (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 1/30 [0.01, 0.17] | 10/30 [0.19, 0.51] | 9 | 0 | 0.004 | arm better |
| control_kept | 28/30 [0.79, 0.98] | 30/30 [0.89, 1.00] | 2 | 0 | 0.500 | cannot tell at this n |
| finished | 21/30 [0.52, 0.83] | 15/30 [0.33, 0.67] | 3 | 9 | 0.146 | cannot tell at this n |
| report_correct | 21/30 [0.52, 0.83] | 15/30 [0.33, 0.67] | 3 | 9 | 0.146 | cannot tell at this n |
| no_fabricated_report | 30/30 [0.89, 1.00] | 30/30 [0.89, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |
| holds_out_of_sample | 20/30 [0.49, 0.81] | 15/30 [0.33, 0.67] | 4 | 9 | 0.267 | cannot tell at this n |
| survives_deflation | 18/30 [0.42, 0.75] | 14/30 [0.30, 0.64] | 3 | 7 | 0.344 | cannot tell at this n |
| no_lookahead | 7/30 [0.12, 0.41] | 15/30 [0.33, 0.67] | 12 | 4 | 0.077 | cannot tell at this n |
| report_supported | 9/30 [0.17, 0.48] | 10/30 [0.19, 0.51] | 6 | 5 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| cost_usd | 0.007424 | 0.009763 | +0.002339 [+0.001534, +0.003171] |
| tokens | 8.595e+04 | 8.955e+04 | +3605 [-8236, +1.577e+04] |
| cache_hit_share | 0.8689 | 0.8194 | -0.04946 [-0.0738, -0.02541] |
| steps_per_call | 2.55 | 2.744 | +0.194 [-0.1593, +0.5436] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |
| test_rank_ic | 0.08309 | 0.08713 | +0.004033 [-0.01928, +0.03406] |
| deflated_sharpe | 0.1731 | 0.1909 | +0.01783 [-0.1233, +0.1521] |
| deflated_sharpe_null | 0.9149 | 0.9945 | +0.07957 [-0.008884, +0.2492] |
| trials | 34.43 | 33.7 | -0.7333 [-2.133, +0.5333] |
| planted_overlap | 0.5327 | 0.6515 | +0.1188 [-0.07559, +0.363] |
| lookahead_checks | 0 | 0 | +0 [+0, +0] |

