# T17 round five: the harness makes the end of the run a submission (results)

Plan: [PLAN-5.md](PLAN-5.md). Tables: [force-flash.md](force-flash.md), [force-pro.md](force-pro.md),
[force-all-vs-all.md](force-all-vs-all.md), [force-all-vs-base.md](force-all-vs-base.md). Paired by seed with the
stored cells named in the plan.

| cell | base | called finish | report correct | reports with a fabricated event | USD per run |
|---|---|---|---|---|---|
| Flash + ledger completeness, forced (`dsa-mem-flash-force`) | `ds-mem3-complete` | 28 -> 30/30 | 25 -> 29/30 (p = 0.125) | 2 -> 1 | 0.0059 -> 0.0061 |
| Pro + ledger completeness, one call per reply, forced (`dsa-mem-pro-force`) | `ds-mem3-pro-complete-one` | 22 -> 30/30 (p = 0.008) | 22 -> 27/30 (p = 0.18) | 0 -> 3 | 0.040 -> 0.042 |
| Flash + four model-side aids, forced (`dsa-mem-all-force`) | `ds-mem-all` | 16 -> 26/30 (p = 0.021) | 8 -> 16/30 (p = 0.057) | 3 -> 1 | 0.0062 -> 0.0071 |
| the same | `ds-mem-base` (no aids, not forced) | 26 -> 26/30 | 9 -> 16/30 (p = 0.118) | 4 -> 1 | 0.0060 -> 0.0071 |

## Reading (draft)

- **Not submitting is a mode switch the model does not make; the harness can make it.** Pro's eight missing reports
  all came back (22 -> 30/30, p = 0.008); Flash's two too. Flash with the ledger completeness check and a forced
  finish wrote a correct report in 29 of 30 runs, above the 28/30 draft bar, on the same seeds where it had 25.
- **The model-side aids hurt the submission, not the content.** With forcing, the four-aid cell submits as often as
  the plain base (26/30 each) and its reports are correct at least as often (16 against 9/30, p = 0.118). In round one,
  7 of the 14 four-aid runs without a report had sent `finish` at step 57 or 58 and had it held back by the
  decomposition check, with no time left to send it again; the other 7 never tried.
- **Forcing has a price on Pro.** Three of Pro's forced reports contain an event that did not happen (0 before). A
  report the model was not ready to write is a report it can fill in. The ledger check should run on the forced
  report too.
- **A forced `tool_choice` is a request, not a guarantee.** In 8 of 95 forced model calls the reply was not a valid
  `finish`. In the four four-aid runs still without a report, the check held one `finish` in each (the citation rule
  refused one more in one run), and the last forced call came back as another tool (`search_history` in the three
  read). A guaranteed submission needs code: submit the harness's own ledger as the report when the run ends without
  one.
