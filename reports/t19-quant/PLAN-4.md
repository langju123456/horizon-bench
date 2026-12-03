# T19 quant S2, round four: keep the reviewer's catch and the submissions (committed before any run)

## Why

Round three ([results-2.md](results-2.md)): a closed-list reviewer that can read the data dictionary let no leaky
factor through (0 of 15 submissions) and raised success 2 -> 10/30, but fewer runs submitted than with the blind
reviewer (20 -> 15, p = 0.23, not distinguishable at n = 30). A reviewer holds the first `finish` back once; when
that `finish` comes in the last step or two, there is no time to fix and resubmit. T17 round five found the same
failure for a report check and fixed submission by forcing `finish` at the end (`force_finish`).

## Change

No new code. Two existing variants added to round three's reviewer cell:
- `deadline`: a notice when five steps are left, so the first `finish` (and the review) tends to come earlier;
- `force_finish`: in the last two steps, calls go out with `tool_choice` fixed to `finish`.

They are added together on purpose: the question is whether the review can keep its catch once the harness leaves
time for it and makes the end a submission, not which of the two does it.

## Cell

`dsa-quant-pin-list-force`: `pin_dictionary,self_check_list,deadline,force_finish`, Flash, thinking disabled,
horizon 40, eval seed indices 0-29. Compared with `dsa-quant-pin-list` (paired; McNemar on finished, no_lookahead,
success) and with `dsa-quant-check` (the self-check tool, 24/30).

## Predictions

- Finished: 15 -> at least 24/30.
- Leaky submissions stay rare (at most 2), so no_lookahead rises to at least 22/30.
- Risk written down before the run: a forced `finish` right after a hold can submit the factor the reviewer
  objected to, unfixed. If leaky submissions rise above 2, the forced end is undoing the review, and the review has
  to come earlier than the end.

Cost about $0.3.
