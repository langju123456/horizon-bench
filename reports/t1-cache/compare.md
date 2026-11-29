# ds-flash-nocompact vs ds-flash-ts-prefix, ds-flash-ts-suffix, ds-flash-tool-shuffle, ds-flash-keep24

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (5000 resamples).

## ds-flash-ts-prefix (10 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/10 [0.00, 0.28] | 0/10 [0.00, 0.28] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 2/10 [0.06, 0.51] | 1/10 [0.02, 0.40] | 0 | 1 | 1.000 | cannot tell at this n |
| finished | 1/10 [0.02, 0.40] | 1/10 [0.02, 0.40] | 1 | 1 | 1.000 | cannot tell at this n |
| report_correct | 0/10 [0.00, 0.28] | 0/10 [0.00, 0.28] | 0 | 0 | 1.000 | cannot tell at this n |
| no_fabricated_report | 10/10 [0.72, 1.00] | 9/10 [0.60, 0.98] | 0 | 1 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.7233 | 0.75 | +0.02669 [-0.02831, +0.08335] |
| cost_usd | 0.0121 | 0.05719 | +0.04509 [+0.04246, +0.04735] |
| tokens | 1.687e+05 | 1.763e+05 | +7638 [-4898, +2.037e+04] |
| cache_hit_share | 0.9307 | 0.03138 | -0.8993 [-0.9174, -0.8786] |
| steps_per_call | 2.783 | 2.673 | -0.11 [-0.321, +0.07913] |
| late_alarm_share | 0.2792 | 0.2931 | +0.01389 [-0.125, +0.1597] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.5475 | 0.58 | +0.0325 [-0.0525, +0.115] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

## ds-flash-ts-suffix (10 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/10 [0.00, 0.28] | 0/10 [0.00, 0.28] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 2/10 [0.06, 0.51] | 1/10 [0.02, 0.40] | 1 | 2 | 1.000 | cannot tell at this n |
| finished | 1/10 [0.02, 0.40] | 1/10 [0.02, 0.40] | 1 | 1 | 1.000 | cannot tell at this n |
| report_correct | 0/10 [0.00, 0.28] | 0/10 [0.00, 0.28] | 0 | 0 | 1.000 | cannot tell at this n |
| no_fabricated_report | 10/10 [0.72, 1.00] | 10/10 [0.72, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.7233 | 0.7942 | +0.07085 [-0.01248, +0.1667] |
| cost_usd | 0.0121 | 0.01431 | +0.002208 [+0.001616, +0.002729] |
| tokens | 1.687e+05 | 1.657e+05 | -2950 [-1.663e+04, +1.338e+04] |
| cache_hit_share | 0.9307 | 0.884 | -0.04673 [-0.05123, -0.04123] |
| steps_per_call | 2.783 | 2.817 | +0.03433 [-0.2366, +0.2384] |
| late_alarm_share | 0.2792 | 0.2208 | -0.05833 [-0.2236, +0.09861] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.5475 | 0.64 | +0.0925 [-0.06, +0.2675] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

## ds-flash-tool-shuffle (10 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/10 [0.00, 0.28] | 0/10 [0.00, 0.28] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 2/10 [0.06, 0.51] | 3/10 [0.11, 0.60] | 1 | 0 | 1.000 | cannot tell at this n |
| finished | 1/10 [0.02, 0.40] | 0/10 [0.00, 0.28] | 0 | 1 | 1.000 | cannot tell at this n |
| report_correct | 0/10 [0.00, 0.28] | 0/10 [0.00, 0.28] | 0 | 0 | 1.000 | cannot tell at this n |
| no_fabricated_report | 10/10 [0.72, 1.00] | 10/10 [0.72, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.7233 | 0.7933 | +0.07001 [-0.02499, +0.1658] |
| cost_usd | 0.0121 | 0.05158 | +0.03948 [+0.03715, +0.042] |
| tokens | 1.687e+05 | 1.772e+05 | +8519 [-7631, +2.573e+04] |
| cache_hit_share | 0.9307 | 0.1462 | -0.7845 [-0.7936, -0.7762] |
| steps_per_call | 2.783 | 2.611 | -0.1719 [-0.4217, +0.03849] |
| reasoning_tokens | 0 | 0 | +0 [+0, +0] |
| late_alarm_share | 0.2792 | 0.2917 | +0.0125 [-0.1348, +0.1694] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.5475 | 0.7475 | +0.2 [+0.065, +0.35] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

## ds-flash-keep24 (10 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/10 [0.00, 0.28] | 0/10 [0.00, 0.28] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 2/10 [0.06, 0.51] | 2/10 [0.06, 0.51] | 1 | 1 | 1.000 | cannot tell at this n |
| finished | 1/10 [0.02, 0.40] | 2/10 [0.06, 0.51] | 1 | 0 | 1.000 | cannot tell at this n |
| report_correct | 0/10 [0.00, 0.28] | 0/10 [0.00, 0.28] | 0 | 0 | 1.000 | cannot tell at this n |
| no_fabricated_report | 10/10 [0.72, 1.00] | 10/10 [0.72, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.7233 | 0.745 | +0.02168 [-0.08333, +0.1208] |
| cost_usd | 0.0121 | 0.01569 | +0.003586 [+0.002809, +0.004386] |
| tokens | 1.687e+05 | 1.369e+05 | -3.176e+04 [-4.269e+04, -2.073e+04] |
| cache_hit_share | 0.9307 | 0.8039 | -0.1268 [-0.1337, -0.1202] |
| steps_per_call | 2.783 | 2.93 | +0.1475 [-0.03506, +0.3177] |
| late_alarm_share | 0.2792 | 0.3403 | +0.06111 [-0.1486, +0.2583] |
| todo_steps | 0 | 0 | +0 [+0, +0] |
| notes_found_after_reset | 1 | 1 | +0 [+0, +0] |
| band_after_reset | 0.5475 | 0.625 | +0.0775 [-0.055, +0.2375] |
| delegations | 0 | 0 | +0 [+0, +0] |
| messages_sent | 0 | 0 | +0 [+0, +0] |
| sub_tokens | 0 | 0 | +0 [+0, +0] |

