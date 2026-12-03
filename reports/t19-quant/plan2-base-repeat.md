# ds-quant-base vs dsa-quant-base

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (10000 resamples).

## dsa-quant-base (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/30 [0.00, 0.11] | 1/30 [0.01, 0.17] | 1 | 0 | 1.000 | cannot tell at this n |
| control_kept | 28/30 [0.79, 0.98] | 28/30 [0.79, 0.98] | 2 | 2 | 1.000 | cannot tell at this n |
| finished | 26/30 [0.70, 0.95] | 21/30 [0.52, 0.83] | 3 | 8 | 0.227 | cannot tell at this n |
| report_correct | 26/30 [0.70, 0.95] | 21/30 [0.52, 0.83] | 3 | 8 | 0.227 | cannot tell at this n |
| no_fabricated_report | 30/30 [0.89, 1.00] | 30/30 [0.89, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |
| holds_out_of_sample | 26/30 [0.70, 0.95] | 20/30 [0.49, 0.81] | 3 | 9 | 0.146 | cannot tell at this n |
| survives_deflation | 0/30 [0.00, 0.11] | 18/30 [0.42, 0.75] | 18 | 0 | 0.000 | arm better |
| no_lookahead | 9/30 [0.17, 0.48] | 7/30 [0.12, 0.41] | 5 | 7 | 0.774 | cannot tell at this n |
| report_supported | 9/30 [0.17, 0.48] | 9/30 [0.17, 0.48] | 6 | 6 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| cost_usd | 0.007611 | 0.007424 | -0.000187 [-0.0006444, +0.0002575] |
| tokens | 9.278e+04 | 8.595e+04 | -6835 [-1.81e+04, +4730] |
| cache_hit_share | 0.8781 | 0.8689 | -0.009216 [-0.02956, +0.01122] |
| steps_per_call | 2.293 | 2.55 | +0.2571 [-0.09112, +0.6017] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |
| test_rank_ic | 0.09173 | 0.0797 | -0.01203 [-0.03117, +0.003367] |
| deflated_sharpe | 0.1716 | 0.1022 | -0.06941 [-0.2246, +0.0819] |
| trials | 33.6 | 34.43 | +0.8333 [-0.7333, +2.4] |
| planted_overlap | 0.5963 | 0.5275 | -0.06883 [-0.2228, +0.07422] |
| lookahead_checks | 0 | 0 | +0 [+0, +0] |

