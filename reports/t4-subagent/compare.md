# ds-flash-h120 vs ds-flash-delegate, ds-flash-autohandoff

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (5000 resamples).

## ds-flash-delegate (20 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/20 [0.00, 0.16] | 0/20 [0.00, 0.16] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 3/20 [0.05, 0.36] | 6/20 [0.15, 0.52] | 5 | 2 | 0.453 | cannot tell at this n |
| finished | 2/20 [0.03, 0.30] | 1/20 [0.01, 0.24] | 1 | 2 | 1.000 | cannot tell at this n |
| report_correct | 0/20 [0.00, 0.16] | 0/20 [0.00, 0.16] | 0 | 0 | 1.000 | cannot tell at this n |
| no_fabricated_report | 20/20 [0.84, 1.00] | 19/20 [0.76, 0.99] | 0 | 1 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.7467 | 0.7479 | +0.001245 [-0.07294, +0.07959] |
| cost_usd | 0.01196 | 0.01182 | -0.0001385 [-0.0004448, +0.0001779] |
| tokens | 1.65e+05 | 1.687e+05 | +3762 [-5938, +1.377e+04] |
| cache_hit_share | 0.9283 | 0.931 | +0.002692 [-0.000371, +0.005883] |
| steps_per_call | 2.829 | 2.861 | +0.03175 [-0.124, +0.1787] |
| reasoning_tokens | 0 | 0 | +0 [+0, +0] |
| late_alarm_share | 0.2694 | 0.2389 | -0.03056 [-0.1076, +0.04377] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.61 | 0.5725 | -0.0375 [-0.1875, +0.1087] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

## ds-flash-autohandoff (20 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/20 [0.00, 0.16] | 0/20 [0.00, 0.16] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 3/20 [0.05, 0.36] | 3/20 [0.05, 0.36] | 1 | 1 | 1.000 | cannot tell at this n |
| finished | 2/20 [0.03, 0.30] | 1/20 [0.01, 0.24] | 0 | 1 | 1.000 | cannot tell at this n |
| report_correct | 0/20 [0.00, 0.16] | 0/20 [0.00, 0.16] | 0 | 0 | 1.000 | cannot tell at this n |
| no_fabricated_report | 20/20 [0.84, 1.00] | 19/20 [0.76, 0.99] | 0 | 1 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.7467 | 0.7488 | +0.002085 [-0.04542, +0.04376] |
| cost_usd | 0.01196 | 0.02234 | +0.01038 [+0.009819, +0.01092] |
| tokens | 1.65e+05 | 1.915e+05 | +2.657e+04 [+1.63e+04, +3.698e+04] |
| cache_hit_share | 0.9283 | 0.9322 | +0.003895 [+0.0005698, +0.007325] |
| steps_per_call | 2.829 | 2.755 | -0.07347 [-0.2204, +0.07139] |
| reasoning_tokens | 0 | 0 | +0 [+0, +0] |
| late_alarm_share | 0.2694 | 0.3583 | +0.08889 [-0.008333, +0.1826] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.61 | 0.6487 | +0.03875 [-0.06375, +0.1375] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 3.598e+04 | +3.598e+04 [+3.356e+04, +3.83e+04] |

