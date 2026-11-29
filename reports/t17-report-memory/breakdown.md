# T17 report memory: where the reports go wrong

Eval seeds 180-209, DeepSeek Flash, one run per seed. Deployment bar: 28/30 reports correct. Written by scripts/t17_report.py from the stored runs; paired tests are in memory.md.

| arm | report correct | finished | success | missed, seen | missed, never seen | mis-timed | invented | memory calls | finishes sent back | cost / run |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| base | 9/30 (19 short) | 26/30 | 1/30 | 35 | 0 | 3 | 1 | 0 | 0 | $0.0060 |
| notes | 17/30 (11 short) | 26/30 | 1/30 | 20 | 0 | 0 | 1 | 104 | 0 | $0.0061 |
| search | 11/30 (17 short) | 27/30 | 1/30 | 27 | 0 | 1 | 4 | 21 | 0 | $0.0060 |
| check | 8/30 (20 short) | 28/30 | 2/30 | 29 | 0 | 3 | 4 | 0 | 20 | $0.0064 |
| cite | 8/30 (20 short) | 26/30 | 1/30 | 43 | 0 | 2 | 3 | 0 | 14 | $0.0064 |
| ledger | 24/30 (4 short) | 27/30 | 10/30 | 11 | 1 | 0 | 3 | 0 | 0 | $0.0059 |
| all | 8/30 (20 short) | 16/30 | 1/30 | 49 | 0 | 1 | 2 | 150 | 15 | $0.0062 |
| complete | 30/30 (meets the bar) | 30/30 | 12/30 | 0 | 0 | 0 | 0 | 0 | 0 | $0.0059 |
| autofill | 26/30 (2 short) | 26/30 | 14/30 | 12 | 0 | 0 | 0 | 0 | 0 | $0.0061 |

Missed and wrong-claim columns count events over all runs of the arm. A wrong claim is "mis-timed" when the same run also missed a real event of that type.
