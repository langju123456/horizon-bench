# hb regress on known changes

Generated with `hb regress --resamples 3000` against `baseline.json` (set from the batches in `suite.toml`).

## T11 round 1: the Flash profile v1, checked by the item for its base cell

`hb regress --use "full, seeds 60-89: called finish=ds-flash-full-pf"`

| item | batch | seeds | metric | baseline | current | difference [95 % CI] | tolerated drop | status |
|---|---|---|---|---|---|---|---|---|
| full, seeds 60-89: called finish | `ds-flash-full-pf` vs `ds-flash-full-90` | 30 paired | finished | 0.333 | 0.0667 | -0.267 [-0.467, -0.0667] | 0.05 | **regressed** |

## T11 round 2: the Flash profile v2 against the step-budget notes alone (seeds 90-119)

| item | batch | seeds | metric | baseline | current | difference [95 % CI] | tolerated drop | status |
|---|---|---|---|---|---|---|---|---|
| step-budget notes: called finish | `ds-flash-full-pf2` vs `ds-flash-full-ab-budget` | 30 paired | finished | 0.933 | 0.833 | -0.1 [-0.267, +0.0667] | 0.05 | **pass** |
| step-budget notes: report correct | `ds-flash-full-pf2` vs `ds-flash-full-ab-budget` | 30 paired | report_correct | 0.433 | 0.233 | -0.2 [-0.433, +0] | 0.05 | **pass** |

## T10: the code loop against `full` for the same three Flash checks (seeds 0-29)

| item | batch | seeds | metric | baseline | current | difference [95 % CI] | tolerated drop | status |
|---|---|---|---|---|---|---|---|---|
| full: kept control | `ds-flash-full-offload` vs `ds-flash-full` | 30 paired | control_kept | 0.867 | 0.967 | +0.1 [-0.0333, +0.233] | 0.05 | **pass** |
| full: called finish | `ds-flash-full-offload` vs `ds-flash-full` | 30 paired | finished | 0.233 | 0.733 | +0.5 [+0.333, +0.667] | 0.05 | **better** |
| full: late alarms | `ds-flash-full-offload` vs `ds-flash-full` | 30 paired | late_alarm_share | 0.167 | 0.0833 | -0.0833 [-0.175, -0] | 0.05 | **pass** |
| full: cost per run | `ds-flash-full-offload` vs `ds-flash-full` | 30 paired | cost_usd | 0.00593 | 0.00581 | -0.000118 [-0.000272, +2.66e-05] | 0.0005 | **pass** |
