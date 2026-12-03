# dsa-quant-base vs dsa-quant-dates, dsa-quant-check, dsa-quant-critic, dsa-quant-critic-list

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (10000 resamples).

## dsa-quant-dates (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 1/30 [0.01, 0.17] | 6/30 [0.10, 0.37] | 6 | 1 | 0.125 | cannot tell at this n |
| control_kept | 28/30 [0.79, 0.98] | 27/30 [0.74, 0.97] | 2 | 3 | 1.000 | cannot tell at this n |
| finished | 21/30 [0.52, 0.83] | 19/30 [0.46, 0.78] | 6 | 8 | 0.791 | cannot tell at this n |
| report_correct | 21/30 [0.52, 0.83] | 19/30 [0.46, 0.78] | 6 | 8 | 0.791 | cannot tell at this n |
| no_fabricated_report | 30/30 [0.89, 1.00] | 30/30 [0.89, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |
| holds_out_of_sample | 20/30 [0.49, 0.81] | 18/30 [0.42, 0.75] | 5 | 7 | 0.774 | cannot tell at this n |
| survives_deflation | 18/30 [0.42, 0.75] | 18/30 [0.42, 0.75] | 7 | 7 | 1.000 | cannot tell at this n |
| no_lookahead | 7/30 [0.12, 0.41] | 14/30 [0.30, 0.64] | 10 | 3 | 0.092 | cannot tell at this n |
| report_supported | 9/30 [0.17, 0.48] | 8/30 [0.14, 0.44] | 5 | 6 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| cost_usd | 0.007424 | 0.007593 | +0.0001698 [-0.0002553, +0.0005963] |
| tokens | 8.595e+04 | 8.667e+04 | +723 [-1.08e+04, +1.217e+04] |
| cache_hit_share | 0.8689 | 0.8645 | -0.004375 [-0.02223, +0.01411] |
| steps_per_call | 2.55 | 2.613 | +0.06251 [-0.2628, +0.4045] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |
| test_rank_ic | 0.07996 | 0.08772 | +0.007754 [-0.002454, +0.01765] |
| deflated_sharpe | 0.04949 | 0.06569 | +0.0162 [-0.0163, +0.05372] |
| deflated_sharpe_null | 0.9843 | 0.989 | +0.004638 [-0.003823, +0.01452] |
| trials | 34.43 | 34.57 | +0.1333 [-1.2, +1.567] |
| planted_overlap | 0.5209 | 0.6358 | +0.1149 [+0.023, +0.2053] |
| lookahead_checks | 0 | 0 | +0 [+0, +0] |

## dsa-quant-check (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 1/30 [0.01, 0.17] | 7/30 [0.12, 0.41] | 7 | 1 | 0.070 | cannot tell at this n |
| control_kept | 28/30 [0.79, 0.98] | 23/30 [0.59, 0.88] | 2 | 7 | 0.180 | cannot tell at this n |
| finished | 21/30 [0.52, 0.83] | 24/30 [0.63, 0.90] | 6 | 3 | 0.508 | cannot tell at this n |
| report_correct | 21/30 [0.52, 0.83] | 24/30 [0.63, 0.90] | 6 | 3 | 0.508 | cannot tell at this n |
| no_fabricated_report | 30/30 [0.89, 1.00] | 30/30 [0.89, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |
| holds_out_of_sample | 20/30 [0.49, 0.81] | 21/30 [0.52, 0.83] | 6 | 5 | 1.000 | cannot tell at this n |
| survives_deflation | 18/30 [0.42, 0.75] | 18/30 [0.42, 0.75] | 6 | 6 | 1.000 | cannot tell at this n |
| no_lookahead | 7/30 [0.12, 0.41] | 24/30 [0.63, 0.90] | 18 | 1 | 0.000 | arm better |
| report_supported | 9/30 [0.17, 0.48] | 11/30 [0.22, 0.54] | 6 | 4 | 0.754 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| cost_usd | 0.007424 | 0.007824 | +0.0004003 [-0.0001011, +0.0008521] |
| tokens | 8.595e+04 | 1.024e+05 | +1.649e+04 [+5155, +2.718e+04] |
| cache_hit_share | 0.8689 | 0.8918 | +0.02295 [+0.00377, +0.04083] |
| steps_per_call | 2.55 | 2.04 | -0.5098 [-0.8188, -0.1745] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |
| test_rank_ic | 0.0816 | 0.05908 | -0.02252 [-0.05066, +0.006045] |
| deflated_sharpe | 0.1137 | 0.01027 | -0.1035 [-0.2209, -0.01076] |
| deflated_sharpe_null | 0.9354 | 0.844 | -0.09143 [-0.2789, +0.09013] |
| trials | 34.43 | 28.73 | -5.7 [-7.7, -3.9] |
| planted_overlap | 0.5337 | 0.4192 | -0.1145 [-0.331, +0.1125] |
| lookahead_checks | 0 | 1.444 | +1.444 [+1.056, +1.889] |

## dsa-quant-critic (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 1/30 [0.01, 0.17] | 3/30 [0.03, 0.26] | 3 | 1 | 0.625 | cannot tell at this n |
| control_kept | 28/30 [0.79, 0.98] | 27/30 [0.74, 0.97] | 2 | 3 | 1.000 | cannot tell at this n |
| finished | 21/30 [0.52, 0.83] | 25/30 [0.66, 0.93] | 8 | 4 | 0.388 | cannot tell at this n |
| report_correct | 21/30 [0.52, 0.83] | 25/30 [0.66, 0.93] | 8 | 4 | 0.388 | cannot tell at this n |
| no_fabricated_report | 30/30 [0.89, 1.00] | 30/30 [0.89, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |
| holds_out_of_sample | 20/30 [0.49, 0.81] | 24/30 [0.63, 0.90] | 9 | 5 | 0.424 | cannot tell at this n |
| survives_deflation | 18/30 [0.42, 0.75] | 22/30 [0.56, 0.86] | 10 | 6 | 0.454 | cannot tell at this n |
| no_lookahead | 7/30 [0.12, 0.41] | 9/30 [0.17, 0.48] | 8 | 6 | 0.791 | cannot tell at this n |
| report_supported | 9/30 [0.17, 0.48] | 6/30 [0.10, 0.37] | 3 | 6 | 0.508 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| cost_usd | 0.007424 | 0.009466 | +0.002042 [+0.001373, +0.002664] |
| tokens | 8.595e+04 | 9.558e+04 | +9627 [-1777, +2.106e+04] |
| cache_hit_share | 0.8689 | 0.8253 | -0.04357 [-0.06681, -0.02084] |
| steps_per_call | 2.55 | 2.399 | -0.151 [-0.4754, +0.1852] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |
| test_rank_ic | 0.0818 | 0.08491 | +0.003106 [-0.02085, +0.02782] |
| deflated_sharpe | 0.07809 | 0.09121 | +0.01312 [-0.09184, +0.1141] |
| deflated_sharpe_null | 0.9295 | 0.931 | +0.001582 [-0.1742, +0.175] |
| trials | 34.43 | 33.07 | -1.367 [-2.833, +0.1333] |
| planted_overlap | 0.552 | 0.584 | +0.03195 [-0.1718, +0.2366] |
| lookahead_checks | 0 | 0 | +0 [+0, +0] |

## dsa-quant-critic-list (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 1/30 [0.01, 0.17] | 2/30 [0.02, 0.21] | 1 | 0 | 1.000 | cannot tell at this n |
| control_kept | 28/30 [0.79, 0.98] | 27/30 [0.74, 0.97] | 2 | 3 | 1.000 | cannot tell at this n |
| finished | 21/30 [0.52, 0.83] | 20/30 [0.49, 0.81] | 5 | 6 | 1.000 | cannot tell at this n |
| report_correct | 21/30 [0.52, 0.83] | 20/30 [0.49, 0.81] | 5 | 6 | 1.000 | cannot tell at this n |
| no_fabricated_report | 30/30 [0.89, 1.00] | 30/30 [0.89, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |
| holds_out_of_sample | 20/30 [0.49, 0.81] | 20/30 [0.49, 0.81] | 6 | 6 | 1.000 | cannot tell at this n |
| survives_deflation | 18/30 [0.42, 0.75] | 18/30 [0.42, 0.75] | 6 | 6 | 1.000 | cannot tell at this n |
| no_lookahead | 7/30 [0.12, 0.41] | 8/30 [0.14, 0.44] | 6 | 5 | 1.000 | cannot tell at this n |
| report_supported | 9/30 [0.17, 0.48] | 6/30 [0.10, 0.37] | 3 | 6 | 0.508 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| cost_usd | 0.007424 | 0.00936 | +0.001936 [+0.001213, +0.002674] |
| tokens | 8.595e+04 | 9.896e+04 | +1.301e+04 [+5260, +2.069e+04] |
| cache_hit_share | 0.8689 | 0.8428 | -0.02605 [-0.04536, -0.007328] |
| steps_per_call | 2.55 | 2.319 | -0.2317 [-0.4332, -0.03243] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |
| test_rank_ic | 0.0779 | 0.08031 | +0.002407 [-0.01556, +0.02433] |
| deflated_sharpe | 0.1335 | 0.0855 | -0.04805 [-0.2025, +0.08429] |
| deflated_sharpe_null | 0.9236 | 0.9601 | +0.03655 [-0.06724, +0.1918] |
| trials | 34.43 | 33.43 | -1 [-2.533, +0.5333] |
| planted_overlap | 0.5024 | 0.5491 | +0.04664 [-0.1031, +0.2153] |
| lookahead_checks | 0 | 0 | +0 [+0, +0] |

