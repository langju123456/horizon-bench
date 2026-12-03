# dsa-quant-check vs dsa-quant-pin-list-force

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (10000 resamples).

## dsa-quant-pin-list-force (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 7/30 [0.12, 0.41] | 15/30 [0.33, 0.67] | 10 | 2 | 0.039 | arm better |
| control_kept | 23/30 [0.59, 0.88] | 30/30 [0.89, 1.00] | 7 | 0 | 0.016 | arm better |
| finished | 24/30 [0.63, 0.90] | 30/30 [0.89, 1.00] | 6 | 0 | 0.031 | arm better |
| report_correct | 24/30 [0.63, 0.90] | 30/30 [0.89, 1.00] | 6 | 0 | 0.031 | arm better |
| no_fabricated_report | 30/30 [0.89, 1.00] | 30/30 [0.89, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |
| holds_out_of_sample | 21/30 [0.52, 0.83] | 30/30 [0.89, 1.00] | 9 | 0 | 0.004 | arm better |
| survives_deflation | 18/30 [0.42, 0.75] | 27/30 [0.74, 0.97] | 9 | 0 | 0.004 | arm better |
| no_lookahead | 24/30 [0.63, 0.90] | 30/30 [0.89, 1.00] | 6 | 0 | 0.031 | arm better |
| report_supported | 11/30 [0.22, 0.54] | 19/30 [0.46, 0.78] | 13 | 5 | 0.096 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| cost_usd | 0.007824 | 0.01136 | +0.003537 [+0.002834, +0.004216] |
| tokens | 1.024e+05 | 9.304e+04 | -9398 [-1.696e+04, -1729] |
| cache_hit_share | 0.8918 | 0.7768 | -0.115 [-0.1348, -0.0958] |
| steps_per_call | 2.04 | 2.643 | +0.6027 [+0.3978, +0.8082] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |
| test_rank_ic | 0.06456 | 0.09318 | +0.02862 [+0.01532, +0.0439] |
| deflated_sharpe | 0.03116 | 0.1664 | +0.1353 [+0.02143, +0.2675] |
| deflated_sharpe_null | 0.8796 | 0.9921 | +0.1125 [+0.02389, +0.2288] |
| trials | 28.73 | 32.93 | +4.2 [+2.133, +6.533] |
| planted_overlap | 0.4634 | 0.7404 | +0.277 [+0.1746, +0.3934] |
| lookahead_checks | 1.583 | 0 | -1.583 [-2, -1.208] |

