# ds-flash-todo-noremind vs ds-flash-todo, seed indices 30-59

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (5000 resamples).

## ds-flash-todo (30 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 16/30 [0.36, 0.70] | 16/30 [0.36, 0.70] | 5 | 5 | 1.000 | cannot tell at this n |
| finished | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| report_correct | 0/30 [0.00, 0.11] | 0/30 [0.00, 0.11] | 0 | 0 | 1.000 | cannot tell at this n |
| no_fabricated_report | 30/30 [0.89, 1.00] | 30/30 [0.89, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.8272 | 0.8611 | +0.03388 [-0.01222, +0.08611] |
| cost_usd | 0.005694 | 0.006192 | +0.000498 [+0.0003289, +0.000669] |
| tokens | 7.48e+04 | 7.412e+04 | -681.8 [-3629, +2179] |
| cache_hit_share | 0.9259 | 0.9189 | -0.007015 [-0.009831, -0.004369] |
| steps_per_call | 2.927 | 3.006 | +0.07925 [-0.02646, +0.1816] |
| late_alarm_share | 0.1467 | 0.105 | -0.04167 [-0.1017, +0.01167] |
| todo_steps | 1.033 | 3.067 | +2.033 [+1.533, +2.467] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.6167 | 0.6883 | +0.07167 [-0.045, +0.1917] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

