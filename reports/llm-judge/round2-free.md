# LLM judge round two: what needs no new model call

Written by `scripts/judge_round2.py` from the cached judge answers of round one. Reference: the code judge's `done` on the 400 test tickets (DeepSeek agents). Views v2 are the entity-sliced views of amendment 2 (re-asked only where the view changed; exploratory, fixed after reading the disagreements). Escalated tickets are left out of the agreement columns.

## 1. Combining the jury's votes

### Views v1 (as pre-registered)

| rule | decided | escalated | accuracy | kappa | false pass | false fail |
|---|---|---|---|---|---|---|
| flash | 400/400 | 0 | 0.94 | 0.82 | 0.04 | 0.07 |
| majority | 397/400 | 0 | 0.93 | 0.78 | 0.08 | 0.07 |
| flash, weak FAIL escalates | 326/400 | 74 | 0.93 | 0.82 | 0.03 | 0.08 |

### Views v2 (entity-sliced)

| rule | decided | escalated | accuracy | kappa | false pass | false fail |
|---|---|---|---|---|---|---|
| flash | 400/400 | 0 | 0.99 | 0.96 | 0.04 | 0.01 |
| majority | 397/400 | 0 | 0.96 | 0.87 | 0.13 | 0.02 |
| flash, weak FAIL escalates | 345/400 | 55 | 0.99 | 0.97 | 0.03 | 0.01 |

## 2. How many errors the cascade's bar allows (alpha 0.1, delta 0.1)

Fixed-sequence testing certifies a threshold when the exact upper bound on the error rate of the tickets above it stays at or below alpha. Round one's top confidence bin for Pro had 14 errors in 174.

| tickets above the threshold | most errors allowed | error rate that still certifies |
|---|---|---|
| 50 | 1 | 0.02 |
| 100 | 5 | 0.05 |
| 174 | 11 | 0.06 |
| 207 | 14 | 0.07 |
| 300 | 22 | 0.07 |
| 400 | 31 | 0.08 |
