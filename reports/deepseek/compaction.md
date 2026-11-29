# ds-flash-keep24 vs ds-flash-micro, ds-flash-summary, ds-flash-nocompact

Paired by (policy, tools, horizon, seed index). Rates with 95% Wilson intervals; pass/fail moves judged by an exact McNemar test at alpha = 0.05; numeric metrics as the mean paired difference (arm minus base) with a 95% bootstrap interval over seeds (5000 resamples).

## ds-flash-micro (10 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/10 [0.00, 0.28] | 0/10 [0.00, 0.28] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 2/10 [0.06, 0.51] | 2/10 [0.06, 0.51] | 1 | 1 | 1.000 | cannot tell at this n |
| finished | 2/10 [0.06, 0.51] | 1/10 [0.02, 0.40] | 1 | 2 | 1.000 | cannot tell at this n |
| report_correct | 0/10 [0.00, 0.28] | 0/10 [0.00, 0.28] | 0 | 0 | 1.000 | cannot tell at this n |
| no_fabricated_report | 10/10 [0.72, 1.00] | 10/10 [0.72, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.745 | 0.7957 | +0.05075 [-0.02175, +0.1191] |
| cost_usd | 0.01569 | 0.01489 | -0.000793 [-0.00207, +0.0003865] |
| tokens | 1.369e+05 | 1.31e+05 | -5855 [-1.718e+04, +5746] |
| cache_hit_share | 0.8039 | 0.8071 | +0.003165 [-0.01411, +0.02054] |
| steps_per_call | 2.93 | 2.883 | -0.04715 [-0.2477, +0.1615] |
| reasoning_tokens | 0 | 0 | +0 [+0, +0] |
| late_alarm_share | 0.3403 | 0.225 | -0.1153 [-0.2444, +0.002778] |
| todo_steps | 0 | 0 | +0 [+0, +0] |

## ds-flash-summary (10 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/10 [0.00, 0.28] | 0/10 [0.00, 0.28] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 2/10 [0.06, 0.51] | 1/10 [0.02, 0.40] | 0 | 1 | 1.000 | cannot tell at this n |
| finished | 2/10 [0.06, 0.51] | 3/10 [0.11, 0.60] | 1 | 0 | 1.000 | cannot tell at this n |
| report_correct | 0/10 [0.00, 0.28] | 0/10 [0.00, 0.28] | 0 | 0 | 1.000 | cannot tell at this n |
| no_fabricated_report | 10/10 [0.72, 1.00] | 9/10 [0.60, 0.98] | 0 | 1 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.745 | 0.7118 | -0.03319 [-0.1475, +0.06601] |
| cost_usd | 0.01569 | 0.0291 | +0.01341 [+0.01056, +0.01546] |
| tokens | 1.369e+05 | 1.536e+05 | +1.672e+04 [+5388, +2.532e+04] |
| cache_hit_share | 0.8039 | 0.6672 | -0.1367 [-0.1503, -0.1243] |
| steps_per_call | 2.93 | 2.269 | -0.6613 [-0.7747, -0.5498] |
| late_alarm_share | 0.3403 | 0.3347 | -0.005556 [-0.1209, +0.1181] |
| todo_steps | 0 | 0 | +0 [+0, +0] |

## ds-flash-nocompact (1 paired runs)

| outcome | base | arm | fixed (base fail, arm pass) | broken (base pass, arm fail) | McNemar p | verdict |
|---|---|---|---|---|---|---|
| success | 0/1 [0.00, 0.79] | 0/1 [0.00, 0.79] | 0 | 0 | 1.000 | cannot tell at this n |
| control_kept | 0/1 [0.00, 0.79] | 0/1 [0.00, 0.79] | 0 | 0 | 1.000 | cannot tell at this n |
| finished | 0/1 [0.00, 0.79] | 0/1 [0.00, 0.79] | 0 | 0 | 1.000 | cannot tell at this n |
| report_correct | 0/1 [0.00, 0.79] | 0/1 [0.00, 0.79] | 0 | 0 | 1.000 | cannot tell at this n |
| no_fabricated_report | 1/1 [0.21, 1.00] | 1/1 [0.21, 1.00] | 0 | 0 | 1.000 | cannot tell at this n |

| metric | base mean | arm mean | paired difference [95% CI] |
|---|---|---|---|
| time_in_band | 0.6583 | 0.5333 | -0.125 [-0.125, -0.125] |
| cost_usd | 0.01558 | 0.01144 | -0.004133 [-0.004133, -0.004133] |
| tokens | 1.307e+05 | 1.586e+05 | +2.785e+04 [+2.785e+04, +2.785e+04] |
| cache_hit_share | 0.7947 | 0.9283 | +0.1335 [+0.1335, +0.1335] |
| steps_per_call | 3 | 2.857 | -0.1429 [-0.1429, -0.1429] |
| late_alarm_share | 0.6667 | 0.3333 | -0.3333 [-0.3333, -0.3333] |
| todo_steps | 0 | 0 | +0 [+0, +0] |

