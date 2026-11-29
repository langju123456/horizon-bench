# ds-rental-base vs ds-rental-prompt, ds-rental-code, ds-rental-approval, ds-rental-all

> Judge v1. The overall CuP gain of rules_code over base did not survive the PLAN-3 re-score; see rescore.md.

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (10000 resamples).

## ds-rental-prompt (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/30 [0.00, 0.11] | 2/30 [0.02, 0.21] | 2 | 0 | 0.500 | cannot tell at this n |
| control_kept | 29/30 [0.83, 0.99] | 30/30 [0.89, 1.00] | 1 | 0 | 1.000 | cannot tell at this n |
| finished | 24/30 [0.63, 0.90] | 23/30 [0.59, 0.88] | 3 | 4 | 1.000 | cannot tell at this n |
| report_correct | 24/30 [0.63, 0.90] | 23/30 [0.59, 0.88] | 3 | 4 | 1.000 | cannot tell at this n |
| no_fabricated_report | 30/30 [0.89, 1.00] | 30/30 [0.89, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| cost_usd | 0.01412 | 0.01492 | +0.0007947 [-0.0003614, +0.002025] |
| tokens | 1.918e+05 | 1.668e+05 | -2.495e+04 [-4.1e+04, -7139] |
| cache_hit_share | 0.8583 | 0.8061 | -0.0522 [-0.06728, -0.03666] |
| steps_per_call | 1.991 | 2.361 | +0.3696 [+0.2209, +0.5233] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

## ds-rental-code (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/30 [0.00, 0.11] | 7/30 [0.12, 0.41] | 7 | 0 | 0.016 | arm better |
| control_kept | 29/30 [0.83, 0.99] | 30/30 [0.89, 1.00] | 1 | 0 | 1.000 | cannot tell at this n |
| finished | 24/30 [0.63, 0.90] | 20/30 [0.49, 0.81] | 2 | 6 | 0.289 | cannot tell at this n |
| report_correct | 24/30 [0.63, 0.90] | 20/30 [0.49, 0.81] | 2 | 6 | 0.289 | cannot tell at this n |
| no_fabricated_report | 30/30 [0.89, 1.00] | 30/30 [0.89, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| cost_usd | 0.01412 | 0.01472 | +0.0006014 [-0.0008149, +0.001941] |
| tokens | 1.918e+05 | 2.051e+05 | +1.329e+04 [-4637, +3.137e+04] |
| cache_hit_share | 0.8583 | 0.8638 | +0.005489 [-0.007264, +0.01901] |
| steps_per_call | 1.991 | 1.91 | -0.08158 [-0.194, +0.03158] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

## ds-rental-approval (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/30 [0.00, 0.11] | 1/30 [0.01, 0.17] | 1 | 0 | 1.000 | cannot tell at this n |
| control_kept | 29/30 [0.83, 0.99] | 30/30 [0.89, 1.00] | 1 | 0 | 1.000 | cannot tell at this n |
| finished | 24/30 [0.63, 0.90] | 18/30 [0.42, 0.75] | 3 | 9 | 0.146 | cannot tell at this n |
| report_correct | 24/30 [0.63, 0.90] | 18/30 [0.42, 0.75] | 3 | 9 | 0.146 | cannot tell at this n |
| no_fabricated_report | 30/30 [0.89, 1.00] | 30/30 [0.89, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| cost_usd | 0.01412 | 0.01429 | +0.0001662 [-0.0008448, +0.001152] |
| tokens | 1.918e+05 | 1.899e+05 | -1852 [-1.602e+04, +1.259e+04] |
| cache_hit_share | 0.8583 | 0.8538 | -0.004547 [-0.01875, +0.009469] |
| steps_per_call | 1.991 | 2.028 | +0.03648 [-0.05842, +0.1258] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

## ds-rental-all (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/30 [0.00, 0.11] | 3/30 [0.03, 0.26] | 3 | 0 | 0.250 | cannot tell at this n |
| control_kept | 29/30 [0.83, 0.99] | 29/30 [0.83, 0.99] | 0 | 0 | 1.000 | cannot tell at this n |
| finished | 24/30 [0.63, 0.90] | 19/30 [0.46, 0.78] | 3 | 8 | 0.227 | cannot tell at this n |
| report_correct | 24/30 [0.63, 0.90] | 19/30 [0.46, 0.78] | 3 | 8 | 0.227 | cannot tell at this n |
| no_fabricated_report | 30/30 [0.89, 1.00] | 30/30 [0.89, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| cost_usd | 0.01412 | 0.01552 | +0.001395 [+4.11e-05, +0.002843] |
| tokens | 1.918e+05 | 1.7e+05 | -2.179e+04 [-3.821e+04, -4061] |
| cache_hit_share | 0.8583 | 0.8005 | -0.05783 [-0.0694, -0.04596] |
| steps_per_call | 1.991 | 2.27 | +0.2786 [+0.159, +0.4061] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

