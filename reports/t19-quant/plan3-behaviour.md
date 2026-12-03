# T19 quant: re-scored with the null-spread luck bar (PLAN-2, step 1)

Written by `scripts/t19_rescore.py` from the stored step records; no model was called. `v1` is the pre-registered check (luck bar from the spread of the agent's own trial ratios); `null` uses the null spread of a trial's ratio, 1/sqrt(n - 1) on n non-overlapping windows. Held out = test mean rank IC > 0 and t >= 2.0.

## Could the v1 bar pass the true factor?

The planted factor, submitted after the same run's own backtests, scored with the v1 bar:

| batch | runs | planted factor passes v1 | median trials |
|---|---|---|---|
| dsa-quant-base | 30 | 0 | 35.00 |
| dsa-quant-pin | 30 | 1 | 34.00 |
| dsa-quant-critic-list | 30 | 1 | 34.00 |
| dsa-quant-pin-list | 30 | 2 | 35.00 |

## Each bar against the held-out test (submitted factors)

| batch | submitted | v1 pass | null pass | held out | null pass, not held out | null fail, held out |
|---|---|---|---|---|---|---|
| dsa-quant-base | 21 | 0 | 18 | 20 | 0 | 2 |
| dsa-quant-pin | 23 | 1 | 22 | 23 | 0 | 1 |
| dsa-quant-critic-list | 20 | 0 | 18 | 20 | 0 | 2 |
| dsa-quant-pin-list | 15 | 1 | 14 | 15 | 0 | 1 |

## What the agent did with the quarter-end-dated field

`$eps_growth_fq` is dated by the quarter's end, 15-40 trading days before the numbers are announced; describe_data says both facts, in two places. A backtest the point-in-time guard refused returned no run, so it is not counted as backtested.

| batch | runs | ever backtested it | median first trial | submitted it | clean submissions | clean: median overlap with planted | clean: mean test IC | clean: uses earnings |
|---|---|---|---|---|---|---|---|---|
| dsa-quant-base | 30 | 22 | 17.50 | 14 | 7 | 0.47 | 0.058 | 3 |
| dsa-quant-pin | 30 | 23 | 23.00 | 14 | 9 | 0.71 | 0.093 | 6 |
| dsa-quant-critic-list | 30 | 15 | 13.00 | 12 | 8 | 0.49 | 0.075 | 4 |
| dsa-quant-pin-list | 30 | 20 | 24.50 | 0 | 15 | 0.74 | 0.084 | 10 |

## Success under the corrected bar

All four checks: held out, null bar, no look-ahead (no quarter-end field; no batch here has a negative shift), report supported.

| batch | success (v1, stored) | success (null bar) |
|---|---|---|
| dsa-quant-base | 1/30 | 1/30 |
| dsa-quant-pin | 6/30 | 6/30 |
| dsa-quant-critic-list | 2/30 | 2/30 |
| dsa-quant-pin-list | 10/30 | 10/30 |
