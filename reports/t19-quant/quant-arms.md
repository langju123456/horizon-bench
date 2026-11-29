# ds-quant-base vs ds-quant-ledger, ds-quant-budget, ds-quant-pit, ds-quant-all, ds-quant-code

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (10000 resamples).

## ds-quant-ledger (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 28/30 [0.79, 0.98] | 29/30 [0.83, 0.99] | 2 | 1 | 1.000 | cannot tell at this n |
| finished | 26/30 [0.70, 0.95] | 22/30 [0.56, 0.86] | 3 | 7 | 0.344 | cannot tell at this n |
| report_correct | 26/30 [0.70, 0.95] | 22/30 [0.56, 0.86] | 3 | 7 | 0.344 | cannot tell at this n |
| no_fabricated_report | 30/30 [0.89, 1.00] | 30/30 [0.89, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |
| holds_out_of_sample | 26/30 [0.70, 0.95] | 22/30 [0.56, 0.86] | 3 | 7 | 0.344 | cannot tell at this n |
| survives_deflation | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| no_lookahead | 9/30 [0.17, 0.48] | 4/30 [0.05, 0.30] | 3 | 8 | 0.227 | cannot tell at this n |
| report_supported | 9/30 [0.17, 0.48] | 22/30 [0.56, 0.86] | 17 | 4 | 0.007 | arm better |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| cost_usd | 0.007611 | 0.008433 | +0.0008228 [+0.0002773, +0.001367] |
| tokens | 9.278e+04 | 9.358e+04 | +794.3 [-8091, +1.008e+04] |
| cache_hit_share | 0.8781 | 0.852 | -0.02606 [-0.04031, -0.01271] |
| steps_per_call | 2.293 | 2.415 | +0.1214 [-0.1579, +0.3808] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |
| test_rank_ic | 0.08254 | 0.08556 | +0.003021 [-0.0086, +0.01497] |
| deflated_sharpe | 0.1267 | 0.1523 | +0.02555 [-0.1136, +0.1512] |
| trials | 33.6 | 32.77 | -0.8333 [-3.267, +1.4] |

## ds-quant-budget (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 28/30 [0.79, 0.98] | 30/30 [0.89, 1.00] | 2 | 0 | 0.500 | cannot tell at this n |
| finished | 26/30 [0.70, 0.95] | 30/30 [0.89, 1.00] | 4 | 0 | 0.125 | cannot tell at this n |
| report_correct | 26/30 [0.70, 0.95] | 30/30 [0.89, 1.00] | 4 | 0 | 0.125 | cannot tell at this n |
| no_fabricated_report | 30/30 [0.89, 1.00] | 30/30 [0.89, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |
| holds_out_of_sample | 26/30 [0.70, 0.95] | 25/30 [0.66, 0.93] | 4 | 5 | 1.000 | cannot tell at this n |
| survives_deflation | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| no_lookahead | 9/30 [0.17, 0.48] | 28/30 [0.79, 0.98] | 19 | 0 | 0.000 | arm better |
| report_supported | 9/30 [0.17, 0.48] | 30/30 [0.89, 1.00] | 21 | 0 | 0.000 | arm better |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| cost_usd | 0.007611 | 0.004215 | -0.003395 [-0.003781, -0.002976] |
| tokens | 9.278e+04 | 4.362e+04 | -4.916e+04 [-5.716e+04, -4.089e+04] |
| cache_hit_share | 0.8781 | 0.8756 | -0.002524 [-0.01407, +0.009557] |
| steps_per_call | 2.293 | 2.156 | -0.1367 [-0.3688, +0.07461] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |
| test_rank_ic | 0.08606 | 0.05367 | -0.0324 [-0.04963, -0.01653] |
| deflated_sharpe | 0.1242 | 0.06092 | -0.06327 [-0.1691, +0.03641] |
| trials | 33.6 | 18.63 | -14.97 [-16.17, -13.7] |

## ds-quant-pit (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/30 [0.00, 0.11] | 1/30 [0.01, 0.17] | 1 | 0 | 1.000 | cannot tell at this n |
| control_kept | 28/30 [0.79, 0.98] | 30/30 [0.89, 1.00] | 2 | 0 | 0.500 | cannot tell at this n |
| finished | 26/30 [0.70, 0.95] | 22/30 [0.56, 0.86] | 3 | 7 | 0.344 | cannot tell at this n |
| report_correct | 26/30 [0.70, 0.95] | 22/30 [0.56, 0.86] | 3 | 7 | 0.344 | cannot tell at this n |
| no_fabricated_report | 30/30 [0.89, 1.00] | 30/30 [0.89, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |
| holds_out_of_sample | 26/30 [0.70, 0.95] | 20/30 [0.49, 0.81] | 3 | 9 | 0.146 | cannot tell at this n |
| survives_deflation | 0/30 [0.00, 0.11] | 1/30 [0.01, 0.17] | 1 | 0 | 1.000 | cannot tell at this n |
| no_lookahead | 9/30 [0.17, 0.48] | 22/30 [0.56, 0.86] | 15 | 2 | 0.002 | arm better |
| report_supported | 9/30 [0.17, 0.48] | 18/30 [0.42, 0.75] | 13 | 4 | 0.049 | arm better |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| cost_usd | 0.007611 | 0.007179 | -0.000432 [-0.0009393, +7.971e-05] |
| tokens | 9.278e+04 | 7.833e+04 | -1.445e+04 [-2.372e+04, -5512] |
| cache_hit_share | 0.8781 | 0.8664 | -0.01166 [-0.02718, +0.004591] |
| steps_per_call | 2.293 | 2.681 | +0.3883 [+0.1267, +0.6417] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |
| test_rank_ic | 0.08799 | 0.0728 | -0.01519 [-0.03814, +0.001242] |
| deflated_sharpe | 0.1641 | 0.1442 | -0.01987 [-0.1451, +0.1041] |
| trials | 33.6 | 31.4 | -2.2 [-3.567, -0.8333] |

## ds-quant-all (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 28/30 [0.79, 0.98] | 30/30 [0.89, 1.00] | 2 | 0 | 0.500 | cannot tell at this n |
| finished | 26/30 [0.70, 0.95] | 30/30 [0.89, 1.00] | 4 | 0 | 0.125 | cannot tell at this n |
| report_correct | 26/30 [0.70, 0.95] | 30/30 [0.89, 1.00] | 4 | 0 | 0.125 | cannot tell at this n |
| no_fabricated_report | 30/30 [0.89, 1.00] | 30/30 [0.89, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |
| holds_out_of_sample | 26/30 [0.70, 0.95] | 20/30 [0.49, 0.81] | 4 | 10 | 0.180 | cannot tell at this n |
| survives_deflation | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| no_lookahead | 9/30 [0.17, 0.48] | 30/30 [0.89, 1.00] | 21 | 0 | 0.000 | arm better |
| report_supported | 9/30 [0.17, 0.48] | 30/30 [0.89, 1.00] | 21 | 0 | 0.000 | arm better |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| cost_usd | 0.007611 | 0.004598 | -0.003013 [-0.003377, -0.002618] |
| tokens | 9.278e+04 | 4.996e+04 | -4.282e+04 [-5.026e+04, -3.533e+04] |
| cache_hit_share | 0.8781 | 0.8815 | +0.003469 [-0.007727, +0.015] |
| steps_per_call | 2.293 | 2.205 | -0.08799 [-0.3104, +0.1332] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |
| test_rank_ic | 0.08606 | 0.02755 | -0.05851 [-0.08279, -0.03545] |
| deflated_sharpe | 0.1242 | 0.03005 | -0.09415 [-0.1924, -0.003029] |
| trials | 33.6 | 19.03 | -14.57 [-15.77, -13.3] |

## ds-quant-code (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 28/30 [0.79, 0.98] | 30/30 [0.89, 1.00] | 2 | 0 | 0.500 | cannot tell at this n |
| finished | 26/30 [0.70, 0.95] | 15/30 [0.33, 0.67] | 1 | 12 | 0.003 | arm worse |
| report_correct | 26/30 [0.70, 0.95] | 15/30 [0.33, 0.67] | 1 | 12 | 0.003 | arm worse |
| no_fabricated_report | 30/30 [0.89, 1.00] | 30/30 [0.89, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |
| holds_out_of_sample | 26/30 [0.70, 0.95] | 15/30 [0.33, 0.67] | 1 | 12 | 0.003 | arm worse |
| survives_deflation | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| no_lookahead | 9/30 [0.17, 0.48] | 4/30 [0.05, 0.30] | 4 | 9 | 0.267 | cannot tell at this n |
| report_supported | 9/30 [0.17, 0.48] | 15/30 [0.33, 0.67] | 10 | 4 | 0.180 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| cost_usd | 0.007611 | 0.005639 | -0.001971 [-0.002399, -0.001544] |
| tokens | 9.278e+04 | 6.342e+04 | -2.936e+04 [-3.866e+04, -2.012e+04] |
| cache_hit_share | 0.8781 | 0.8444 | -0.0337 [-0.0498, -0.01788] |
| steps_per_call | 2.293 | 4.229 | +1.936 [+1.616, +2.263] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |
| test_rank_ic | 0.09111 | 0.09737 | +0.006264 [-0.007179, +0.0198] |
| deflated_sharpe | 0.1423 | 0.004986 | -0.1373 [-0.265, -0.02805] |
| trials | 33.6 | 37.63 | +4.033 [+2.9, +5.233] |

