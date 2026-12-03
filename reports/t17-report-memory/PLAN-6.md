# T17 round six: the harness's ledger fills the report, the harness ends the run (committed before any run)

**Why** (round five, [results-5.md](results-5.md)): forcing `finish` brought reports back, but DeepSeek did not
honour the forced choice in 8 of 95 calls, and a forced report the model was not ready to write can be wrong. Round
two's `mem_autofill` (the harness adds every ledger entry the report does not cover) made every submitted report
correct (26/26) but left 4 runs without a report. The two together are the code-side end of the run: the facts come
from the harness's record, and the harness decides when the run ends.

**Cell**: `dsa-mem-autofill-force` = Flash, thinking disabled, horizon 60, `tool_hint,deadline,mem_autofill,
force_finish`, profile `ablation:budget`, eval seeds 180-209; paired with `ds-mem-autofill` (same settings without
the forced end) and `ds-mem-base`.

**Prediction**: called finish at least 29/30, report correct at least 28/30 (the draft bar), fabricated events at
most 1 report. Cost about $0.2.
