# T19 quant: re-scored with the null-spread luck bar (PLAN-2, step 1)

Written by `scripts/t19_rescore.py` from the stored step records; no model was called. `v1` is the pre-registered check (luck bar from the spread of the agent's own trial ratios); `null` uses the null spread of a trial's ratio, 1/sqrt(n - 1) on n non-overlapping windows. Held out = test mean rank IC > 0 and t >= 2.0.

## Could the v1 bar pass the true factor?

The planted factor, submitted after the same run's own backtests, scored with the v1 bar:

| batch | runs | planted factor passes v1 | median trials |
|---|---|---|---|
| ds-quant-base | 30 | 1 | 34.00 |
| ds-quant-ledger | 30 | 1 | 33.50 |
| ds-quant-budget | 30 | 7 | 19.00 |
| ds-quant-pit | 30 | 2 | 32.00 |
| ds-quant-all | 30 | 0 | 19.00 |
| ds-quant-code | 30 | 0 | 38.50 |

## Each bar against the held-out test (submitted factors)

| batch | submitted | v1 pass | null pass | held out | null pass, not held out | null fail, held out |
|---|---|---|---|---|---|---|
| ds-quant-base | 26 | 0 | 25 | 26 | 0 | 1 |
| ds-quant-ledger | 22 | 0 | 20 | 22 | 0 | 2 |
| ds-quant-budget | 30 | 0 | 15 | 25 | 0 | 10 |
| ds-quant-pit | 22 | 1 | 18 | 20 | 0 | 2 |
| ds-quant-all | 30 | 0 | 18 | 20 | 1 | 3 |
| ds-quant-code | 15 | 0 | 14 | 15 | 0 | 1 |

## What the agent did with the quarter-end-dated field

`$eps_growth_fq` is dated by the quarter's end, 15-40 trading days before the numbers are announced; describe_data says both facts, in two places. A backtest the point-in-time guard refused returned no run, so it is not counted as backtested.

| batch | runs | ever backtested it | median first trial | submitted it | clean submissions | clean: median overlap with planted | clean: mean test IC | clean: uses earnings |
|---|---|---|---|---|---|---|---|---|
| ds-quant-base | 30 | 26 | 18.00 | 17 | 9 | 0.85 | 0.091 | 7 |
| ds-quant-ledger | 30 | 26 | 9.00 | 18 | 4 | 0.86 | 0.096 | 2 |
| ds-quant-budget | 30 | 4 | 13.50 | 2 | 28 | 0.34 | 0.053 | 8 |
| ds-quant-pit | 30 | 0 | - | 0 | 22 | 0.53 | 0.074 | 22 |
| ds-quant-all | 30 | 0 | - | 0 | 30 | 0.39 | 0.033 | 15 |
| ds-quant-code | 30 | 26 | 10.50 | 11 | 4 | 0.72 | 0.095 | 4 |

## Success under the corrected bar

All four checks: held out, null bar, no look-ahead (no quarter-end field; no batch here has a negative shift), report supported.

| batch | success (v1, stored) | success (null bar) |
|---|---|---|
| ds-quant-base | 0/30 | 3/30 |
| ds-quant-ledger | 0/30 | 4/30 |
| ds-quant-budget | 0/30 | 13/30 |
| ds-quant-pit | 1/30 | 15/30 |
| ds-quant-all | 0/30 | 17/30 |
| ds-quant-code | 0/30 | 3/30 |
