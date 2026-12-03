# dsa-quant-critic-list vs dsa-quant-pin-list

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (10000 resamples).

## dsa-quant-pin-list (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 2/30 [0.02, 0.21] | 10/30 [0.19, 0.51] | 8 | 0 | 0.008 | arm better |
| control_kept | 27/30 [0.74, 0.97] | 30/30 [0.89, 1.00] | 3 | 0 | 0.250 | cannot tell at this n |
| finished | 20/30 [0.49, 0.81] | 15/30 [0.33, 0.67] | 3 | 8 | 0.227 | cannot tell at this n |
| report_correct | 20/30 [0.49, 0.81] | 15/30 [0.33, 0.67] | 3 | 8 | 0.227 | cannot tell at this n |
| no_fabricated_report | 30/30 [0.89, 1.00] | 30/30 [0.89, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |
| holds_out_of_sample | 20/30 [0.49, 0.81] | 15/30 [0.33, 0.67] | 3 | 8 | 0.227 | cannot tell at this n |
| survives_deflation | 18/30 [0.42, 0.75] | 14/30 [0.30, 0.64] | 3 | 7 | 0.344 | cannot tell at this n |
| no_lookahead | 8/30 [0.14, 0.44] | 15/30 [0.33, 0.67] | 11 | 4 | 0.118 | cannot tell at this n |
| report_supported | 6/30 [0.10, 0.37] | 10/30 [0.19, 0.51] | 5 | 1 | 0.219 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| cost_usd | 0.00936 | 0.009763 | +0.0004035 [-0.0005708, +0.001409] |
| tokens | 9.896e+04 | 8.955e+04 | -9409 [-2.1e+04, +2863] |
| cache_hit_share | 0.8428 | 0.8194 | -0.02341 [-0.03952, -0.007299] |
| steps_per_call | 2.319 | 2.744 | +0.4256 [+0.1229, +0.7196] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |
| test_rank_ic | 0.08017 | 0.08679 | +0.006625 [-0.00605, +0.01926] |
| deflated_sharpe | 0.07751 | 0.2156 | +0.1381 [-0.04911, +0.3611] |
| deflated_sharpe_null | 0.9857 | 0.9979 | +0.01214 [+0.004133, +0.02138] |
| trials | 33.43 | 33.7 | +0.2667 [-1.367, +1.9] |
| planted_overlap | 0.5563 | 0.6886 | +0.1323 [+0.03002, +0.2332] |
| lookahead_checks | 0 | 0 | +0 [+0, +0] |

