# ds-rental-code vs ds-rental-guided

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (10000 resamples).

## ds-rental-guided (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 7/30 [0.12, 0.41] | 3/30 [0.03, 0.26] | 3 | 7 | 0.344 | cannot tell at this n |
| control_kept | 30/30 [0.89, 1.00] | 29/30 [0.83, 0.99] | 0 | 1 | 1.000 | cannot tell at this n |
| finished | 20/30 [0.49, 0.81] | 18/30 [0.42, 0.75] | 4 | 6 | 0.754 | cannot tell at this n |
| report_correct | 20/30 [0.49, 0.81] | 18/30 [0.42, 0.75] | 4 | 6 | 0.754 | cannot tell at this n |
| no_fabricated_report | 30/30 [0.89, 1.00] | 30/30 [0.89, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| cost_usd | 0.01472 | 0.01495 | +0.0002268 [-0.0009485, +0.001526] |
| tokens | 2.051e+05 | 2.021e+05 | -2960 [-1.879e+04, +1.344e+04] |
| cache_hit_share | 0.8638 | 0.8558 | -0.008012 [-0.02373, +0.007773] |
| steps_per_call | 1.91 | 1.972 | +0.0623 [-0.05094, +0.1791] |
| reasoning_tokens | 0 | 0 | +0 [+0, +0] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

