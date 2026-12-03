# T17 round six: ledger autofill with a forced end (results)

Plan: [PLAN-6.md](PLAN-6.md). Tables: [autofill-force.md](autofill-force.md),
[autofill-force-vs-base.md](autofill-force-vs-base.md). Flash, eval seeds 180-209, paired by seed.

| cell | called finish | report correct | reports with a fabricated event | USD per run |
|---|---|---|---|---|
| `ds-mem-base` (no ledger, not forced) | 26/30 | 9/30 | 4 | 0.0060 |
| `ds-mem-autofill` (harness fills ledger entries in) | 26/30 | 26/30 | 0 | 0.0061 |
| `dsa-mem-autofill-force` (the same, forced end) | 30/30 | **29/30** | 1 | 0.0063 |

## Reading (draft)

- **Code-side facts plus a code-side end meet the bar.** 29 of 30 reports correct (against 9/30 for the base,
  p < 0.001), above the 28/30 draft bar, at 6 % more cost than the base. Against autofill alone the gain is the
  four runs that never submitted (26 -> 30/30 called finish, p = 0.125); every submitted report was already
  correct there.
- **The split of work that follows (draft):** the harness keeps the record of what happened and decides when the
  run ends; the model writes what only it can (the summary, the judgment calls). The same split held for the
  reactor's control loop in T10.
