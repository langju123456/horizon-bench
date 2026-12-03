# T17 round five: is the end of the run a mode switch the harness should make? (committed before any run)

## What the stored runs say (no model call)

1. **Runs that miss the report never try to submit.** In every Flash and Pro cell of rounds one to four, the runs
   that ended without a report made no `finish` call at all; their last five steps are sensor reads, coolant and feed
   moves and notes (Pro round four, `ds-mem3-pro-complete-one`: 8 of 30 runs, 0 finish attempts). The one
   exception is below.
2. **The four model-side aids together lost reports to a send-back that came too late.** In `ds-mem-all` (notes,
   history search, decomposition check, step citations; 16/30 submitted against 26/30 for `ds-mem-base`), 7 of the
   14 runs without a report did call `finish`, at step 57 or 58 of 60, with a report. The decomposition check held
   the first `finish` back once ("go through the event types one by one") and the run ended before a second one.
   The other 7 never tried.
3. **What looked like invented events are mostly real events at the wrong step.** In `ds-flash-one-deadline` (60
   seeds, 51 reports), 14 reports had events the grader counts as fabricated: 16 events, 13 of them a type that did
   happen in that shift, placed more than 5 steps from it; 3 of a type that never happened. Round two's ledger fix
   (cite the harness's alarm ids) addresses exactly this, which fits its effect (9/30 -> 24/30 correct).

Published work points the same way: a reminder at the end raised submission only a little when the model's
failure was a tool call where a report should be (arXiv 2609.08589, which measured `deepseek-v4-flash`; unverified
preprint), and a finish that must cite evidence ids checked by code stopped unsupported finishes (0/66 against 40/66,
arXiv 2608.23623, unverified preprint).

## Change

Variant `force_finish` (`tools.FORCE_FINISH_STEPS_LEFT = 1`): when one step is left after the current one, calls
still queued from an earlier reply are answered "NOT RUN: the run is ending", the model is told once that only
`finish` is accepted, and its calls from then on carry `tool_choice` fixed to `finish`. Two forced attempts per run
(steps 58 and 59 at horizon 60), so a check that holds the first one back still lets the second through.

## Arms (DeepSeek, thinking disabled, horizon 60, profile `ablation:budget`)

| cell | settings | paired with | seeds |
| --- | --- | --- | --- |
| `dsa-mem-flash-force` | Flash, `tool_hint,deadline,mem_complete,force_finish` | `ds-mem3-complete` | 210-239 |
| `dsa-mem-pro-force` | Pro, the same, `--calls-per-reply 1` | `ds-mem3-pro-complete-one` | 210-239 |
| `dsa-mem-all-force` | Flash, `tool_hint,deadline` + the four model-side aids + `force_finish` | `ds-mem-all`, and `ds-mem-base` | 180-209 |

## Measured

Called finish and report correct (exact McNemar, paired by seed), missed and fabricated events per report, cost.
For `dsa-mem-all-force` against `ds-mem-base` (no aids, no forcing): report correct, the question being whether the
aids hurt the content of the report or only its submission.

## Predictions, written before any run

- Called finish about 30/30 in all three arms.
- Flash: report correct about 25-28/30 (round three 25/30 submitted correct of 28): forcing adds the 2 missing.
- Pro: report correct up from 19 toward 25/30; if Pro's forced reports are often wrong, Pro also has a content
  problem that more steps would not fix.
- `dsa-mem-all-force`: submitted back to at least 26/30; report correct not below `ds-mem-base` (9/30). If it is
  below, the aids hurt the content too, not only the timing.

## Cost

Flash runs about $0.006 each, Pro runs at one call per reply up to about $0.06. About $2.2 for the three cells;
cap $10 over every `dsa-*` batch (`scripts/mac_a_line.sh`, group `mem5`). Flash cells run first.
