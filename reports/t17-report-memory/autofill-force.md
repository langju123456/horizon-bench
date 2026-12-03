# ds-mem-autofill vs dsa-mem-autofill-force, seed indices 180-209

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (10000 resamples).

## dsa-mem-autofill-force (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 14/30 [0.30, 0.64] | 12/30 [0.25, 0.58] | 6 | 8 | 0.791 | cannot tell at this n |
| control_kept | 21/30 [0.52, 0.83] | 19/30 [0.46, 0.78] | 0 | 2 | 0.500 | cannot tell at this n |
| finished | 26/30 [0.70, 0.95] | 30/30 [0.89, 1.00] | 4 | 0 | 0.125 | cannot tell at this n |
| report_correct | 26/30 [0.70, 0.95] | 29/30 [0.83, 0.99] | 4 | 1 | 0.375 | cannot tell at this n |
| no_fabricated_report | 30/30 [0.89, 1.00] | 29/30 [0.83, 0.99] | 0 | 1 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8728 | 0.8672 | -0.00556 [-0.03612, +0.02444] |
| cost_usd | 0.006055 | 0.006347 | +0.0002915 [+8.843e-05, +0.0004894] |
| tokens | 7.46e+04 | 7.294e+04 | -1661 [-4912, +1337] |
| cache_hit_share | 0.9068 | 0.8913 | -0.01558 [-0.02364, -0.007743] |
| steps_per_call | 2.843 | 2.879 | +0.03565 [-0.0675, +0.1514] |
| late_alarm_share | 0.07167 | 0.09667 | +0.025 [-0.04333, +0.09167] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.68 | 0.68 | +0 [-0.08, +0.08] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

