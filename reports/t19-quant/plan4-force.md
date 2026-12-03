# dsa-quant-pin-list vs dsa-quant-pin-list-force

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (10000 resamples).

## dsa-quant-pin-list-force (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 10/30 [0.19, 0.51] | 15/30 [0.33, 0.67] | 9 | 4 | 0.267 | cannot tell at this n |
| control_kept | 30/30 [0.89, 1.00] | 30/30 [0.89, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |
| finished | 15/30 [0.33, 0.67] | 30/30 [0.89, 1.00] | 15 | 0 | 0.000 | arm better |
| report_correct | 15/30 [0.33, 0.67] | 30/30 [0.89, 1.00] | 15 | 0 | 0.000 | arm better |
| no_fabricated_report | 30/30 [0.89, 1.00] | 30/30 [0.89, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |
| holds_out_of_sample | 15/30 [0.33, 0.67] | 30/30 [0.89, 1.00] | 15 | 0 | 0.000 | arm better |
| survives_deflation | 14/30 [0.30, 0.64] | 27/30 [0.74, 0.97] | 14 | 1 | 0.001 | arm better |
| no_lookahead | 15/30 [0.33, 0.67] | 30/30 [0.89, 1.00] | 15 | 0 | 0.000 | arm better |
| report_supported | 10/30 [0.19, 0.51] | 19/30 [0.46, 0.78] | 13 | 4 | 0.049 | arm better |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| cost_usd | 0.009763 | 0.01136 | +0.001598 [+0.000613, +0.002599] |
| tokens | 8.955e+04 | 9.304e+04 | +3485 [-6552, +1.334e+04] |
| cache_hit_share | 0.8194 | 0.7768 | -0.04262 [-0.0681, -0.01683] |
| steps_per_call | 2.744 | 2.643 | -0.101 [-0.359, +0.1587] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |
| test_rank_ic | 0.08392 | 0.09093 | +0.007013 [-0.005553, +0.01918] |
| deflated_sharpe | 0.1735 | 0.2686 | +0.0951 [-0.01112, +0.2295] |
| deflated_sharpe_null | 0.9902 | 0.9907 | +0.00058 [-0.02143, +0.01771] |
| trials | 33.7 | 32.93 | -0.7667 [-2.1, +0.6667] |
| planted_overlap | 0.6406 | 0.7024 | +0.06176 [-0.05437, +0.176] |
| lookahead_checks | 0 | 0 | +0 [+0, +0] |

