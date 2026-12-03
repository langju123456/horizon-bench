# T19 quant S2, round four: the reviewer keeps its catch when the harness leaves time and ends the run (results)

Plan: [PLAN-4.md](PLAN-4.md). Tables: [plan4-force.md](plan4-force.md), [plan4-vs-check.md](plan4-vs-check.md),
[plan4-behaviour.md](plan4-behaviour.md). Flash, thinking disabled, horizon 40, eval seed indices 0-29.

| cell | finished | no look-ahead | holds out of sample | success | clean submissions: median overlap with planted |
|---|---|---|---|---|---|
| `dsa-quant-check` (self-check tool) | 24/30 | 24/30 | 21/30 | 7/30 | 0.46 |
| `dsa-quant-pin-list` (reviewer with the dictionary) | 15/30 | 15/30 | 15/30 | 10/30 | 0.74 |
| `dsa-quant-pin-list-force` (+ deadline notice, forced end) | **30/30** | **30/30** | **30/30** | **15/30** | 0.79 |

## Reading (draft)

- **Leaving time and forcing the end keeps every submission and every catch.** Against the reviewer alone:
  finished and no look-ahead 15 -> 30/30 (p < 0.001 each), report supported 10 -> 19/30 (p = 0.049). The reviewer
  held a `finish` in 15 runs; 13 runs submitted in the forced window. The written-down risk (a forced end submits the
  factor the reviewer objected to) did not happen: one submission used the quarter-end field, as `Ref($eps_growth_fq,
  40)`, lagged past the announcement, and it passes the truncation test.
- **Against the self-check tool:** no look-ahead 24 -> 30/30 (p = 0.031), success 7 -> 15/30 (p = 0.039), and the
  clean factors are closer to the planted one (overlap +0.28, 95% +0.17 to +0.39). With the dictionary in its
  prompt the agent also used the announcement-dated earnings field far more (25 of 29 clean submissions against 11
  of 24).
- **Where this leaves the question (draft).** The agent does not catch the leak by itself; a reviewer catches it
  when it is given the reference facts, and the harness has to leave time for the fix and end the run itself. No
  arm here refuses anything in code; round one's code guard reached the same 30/30 by refusing.
