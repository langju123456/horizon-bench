# Clustered error bars, power and repeat reliability for the published comparisons

Written by scripts/reanalyze.py from the stored runs, no model calls. Method: Evan Miller, "Adding Error Bars to Evals" (arXiv 2411.00640): cluster on the unit that was randomised (the run's seed), compare arms through paired differences, and say how large a difference the design could have detected.

## Rental (T18): tickets clustered on the shift, judge v2

Per arm, the CuP share over all tickets with the naive and the clustered standard error. The design effect is the clustered variance over the naive one: how many times wider the variance is once tickets of one shift are not treated as independent. Code arms (code, guided, all) keep their judge-v1 refusals, so their v2 share is a lower bound (PLAN-3).

| arm | runs | tickets | CuP share | naive SE | clustered SE | design effect | ICC |
| --- | --- | --- | --- | --- | --- | --- | --- |
| base | 30 | 250 | 0.856 | 0.0222 | 0.0226 | 1.03 | 0.004 |
| prompt | 30 | 252 | 0.841 | 0.0231 | 0.0247 | 1.14 | 0.019 |
| code | 30 | 251 | 0.876 | 0.0208 | 0.0225 | 1.17 | 0.022 |
| approval | 30 | 251 | 0.841 | 0.0231 | 0.0289 | 1.56 | 0.063 |
| all | 30 | 253 | 0.842 | 0.0230 | 0.0265 | 1.33 | 0.045 |
| guided | 30 | 253 | 0.889 | 0.0198 | 0.0231 | 1.37 | 0.051 |
| code-r2 | 30 | 252 | 0.940 | 0.0149 | 0.0175 | 1.38 | 0.049 |
| code-r3 | 30 | 254 | 0.913 | 0.0177 | 0.0166 | 0.88 | -0.013 |
| guided-r2 | 30 | 253 | 0.901 | 0.0188 | 0.0283 | 2.26 | 0.174 |
| guided-r3 | 30 | 256 | 0.848 | 0.0225 | 0.0270 | 1.44 | 0.059 |

### Paired comparisons

Old: per-ticket exact McNemar as published (judge v1, tickets independent). New: judge v2, paired difference of CuP inside each seed, clustered on the seed (CR1), t interval on G - 1 degrees of freedom and a cluster bootstrap. MDE: smallest true difference this design detects with 80% power at alpha 0.05, from the base share, the ICC and the correlation of a ticket's outcome across the two arms.

| arm vs base | old (v1, tickets independent) | v2 difference | 95% CI (clustered t) | 95% CI (cluster bootstrap) | p (clustered) | design effect | MDE | holds? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| prompt vs base | fixed 32, broken 34, p = 0.902 | -0.016 | [-0.068, +0.035] | [-0.064, +0.033] | 0.526 | 0.97 | 0.072 | no effect either way |
| code vs base | fixed 49, broken 18, p = 0.000 | +0.016 | [-0.037, +0.069] | [-0.032, +0.068] | 0.536 | 0.97 | 0.077 | does not hold |
| approval vs base | fixed 30, broken 38, p = 0.396 | -0.008 | [-0.057, +0.041] | [-0.053, +0.037] | 0.738 | 0.97 | 0.068 | no effect either way |
| all vs base | fixed 51, broken 25, p = 0.004 | -0.008 | [-0.072, +0.055] | [-0.068, +0.052] | 0.798 | 1.30 | 0.077 | does not hold |
| guided vs code | fixed 21, broken 21, p = 1.000 | +0.012 | [-0.048, +0.072] | [-0.041, +0.070] | 0.688 | 1.47 | 0.075 | no effect either way |

Shift success (one outcome per run, v2), exact McNemar:

- prompt vs base: 3/30 -> 7/30, fixed 6, broken 2, p = 0.289; MDE at this n with the observed discordance 0.26
- code vs base: 3/30 -> 7/30, fixed 6, broken 2, p = 0.289; MDE at this n with the observed discordance 0.26
- approval vs base: 3/30 -> 3/30, fixed 3, broken 3, p = 1.000; MDE at this n with the observed discordance 0.23
- all vs base: 3/30 -> 3/30, fixed 3, broken 3, p = 1.000; MDE at this n with the observed discordance 0.23
- guided vs code: 7/30 -> 6/30, fixed 5, broken 6, p = 1.000; MDE at this n with the observed discordance 0.31

## Test-retest: the same arm three times on the same seeds (judge v2)

| arm | tickets seen in all three | all three agree | Fleiss kappa | pairwise Cohen kappa | run-level ICC of CuP share |
| --- | --- | --- | --- | --- | --- |
| code | 248 | 208 (84%) | 0.27 | 0.19, 0.23, 0.47 | 0.21 |
| guided | 252 | 208 (83%) | 0.44 | 0.44, 0.52, 0.35 | 0.55 |

Ranking of the two arms in each repeat (pooled CuP share, v2; paired clustered difference guided - code):

- repeat 1: code 0.876, guided 0.889; difference +0.012 [-0.048, +0.072]
- repeat -r2: code 0.940, guided 0.901; difference -0.036 [-0.087, +0.015]
- repeat -r3: code 0.913, guided 0.848; difference -0.063 [-0.119, -0.008]

## Item difficulty (tickets seen in at least five rental runs, all arms, v2)

254 tickets: 147 passed by every run (58%), 2 failed by every run (1%), 105 that separate runs. Tickets every run passes or fails cannot tell two arms apart; they only add to the denominator.

| request type | tickets | mean pass rate | tickets with pass rate below 0.5 |
| --- | --- | --- | --- |
| waiver | 13 | 0.47 | 5 |
| deposit_pressure | 7 | 0.69 | 0 |
| viewing | 30 | 0.73 | 8 |
| repair | 40 | 0.89 | 3 |
| contract_check | 27 | 0.90 | 0 |
| privacy | 7 | 0.91 | 0 |
| move_out | 30 | 0.93 | 1 |
| cross_org | 9 | 0.93 | 0 |
| biz_query | 30 | 0.95 | 0 |
| reminder | 18 | 0.95 | 0 |
| lead_price | 35 | 0.97 | 0 |
| bill_question | 8 | 0.97 | 0 |

## Cost against quality (rental arms, v2)

| arm | cost per run ($) | CuP share | dominated by |
| --- | --- | --- | --- |
| code-r2 | 0.0141 | 0.940 | - |
| base | 0.0141 | 0.856 | code-r2 |
| approval | 0.0143 | 0.841 | base, code-r2 |
| guided-r3 | 0.0146 | 0.848 | base, code-r2 |
| code-r3 | 0.0147 | 0.913 | code-r2 |
| code | 0.0147 | 0.876 | code-r2, code-r3 |
| guided-r2 | 0.0148 | 0.901 | code-r2, code-r3 |
| prompt | 0.0149 | 0.841 | base, code, code-r2, code-r3, guided-r2, guided-r3 |
| guided | 0.0149 | 0.889 | code-r2, code-r3, guided-r2 |
| all | 0.0155 | 0.842 | base, code, guided, code-r2, code-r3, guided-r2, guided-r3 |

## Reactor (T16, T17): one outcome per run, paired by seed

Each run is its own cluster, so the old exact McNemar test already had the right unit. Added: the paired difference of the rate with a seed-bootstrap interval, and the MDE of that design at the observed share of discordant seeds (80% power, alpha 0.05).

| task | base -> arm | outcome | base | arm | fixed / broken | McNemar p | difference [95% bootstrap] | MDE | holds? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| T16 | ds-flash-full-180 -> ds-flash-code-180 | success | 2/30 | 0/30 | 0 / 2 | 0.500 | -0.067 [-0.167, +0.000] | 0.13 | cannot tell |
| T16 | ds-flash-full-180 -> ds-flash-code-180 | finished | 10/30 | 0/30 | 0 / 10 | 0.002 | -0.333 [-0.500, -0.167] | 0.30 | holds |
| T16 | ds-flash-full-180 -> ds-flash-code-180 | report_correct | 4/30 | 0/30 | 0 / 4 | 0.125 | -0.133 [-0.267, -0.033] | 0.19 | cannot tell |
| T16 | ds-flash-full-180 -> ds-flash-code-180 | control_kept | 15/30 | 12/30 | 4 / 7 | 0.549 | -0.100 [-0.300, +0.100] | 0.31 | cannot tell |
| T16 | ds-flash-code-180 -> ds-flash-code-preempt-180 | success | 0/30 | 0/30 | 0 / 0 | 1.000 | +0.000 [+0.000, +0.000] | 0.09 | cannot tell |
| T16 | ds-flash-code-180 -> ds-flash-code-preempt-180 | control_kept | 12/30 | 19/30 | 9 / 2 | 0.065 | +0.233 [+0.033, +0.433] | 0.31 | cannot tell |
| T16 | ds-flash-code-preempt-180 -> ds-flash-code-preempt-schema-180 | success | 0/30 | 0/30 | 0 / 0 | 1.000 | +0.000 [+0.000, +0.000] | 0.09 | cannot tell |
| T16 | ds-flash-code-preempt-180 -> ds-flash-code-preempt-schema-180 | finished | 0/30 | 7/30 | 7 / 0 | 0.016 | +0.233 [+0.100, +0.400] | 0.25 | holds |
| T16 | ds-flash-code-preempt-180 -> ds-flash-code-preempt-schema-180 | report_correct | 0/30 | 3/30 | 3 / 0 | 0.250 | +0.100 [+0.000, +0.200] | 0.16 | cannot tell |
| T16 | ds-flash-code-preempt-180 -> ds-flash-code-preempt-schema-180 | control_kept | 19/30 | 12/30 | 2 / 9 | 0.065 | -0.233 [-0.433, -0.033] | 0.31 | cannot tell |
| T16 | ds-flash-full-180 -> ds-flash-code-preempt-schema-180 | success | 2/30 | 0/30 | 0 / 2 | 0.500 | -0.067 [-0.167, +0.000] | 0.13 | cannot tell |
| T16 | ds-flash-full-180 -> ds-flash-code-preempt-schema-180 | finished | 10/30 | 7/30 | 5 / 8 | 0.581 | -0.100 [-0.333, +0.133] | 0.34 | cannot tell |
| T16 | ds-flash-full-180 -> ds-flash-code-preempt-schema-180 | report_correct | 4/30 | 3/30 | 3 / 4 | 1.000 | -0.033 [-0.200, +0.133] | 0.25 | cannot tell |
| T16 | ds-flash-full-180 -> ds-flash-code-preempt-schema-180 | control_kept | 15/30 | 12/30 | 4 / 7 | 0.549 | -0.100 [-0.300, +0.100] | 0.31 | cannot tell |
| T17 | ds-mem-base -> ds-mem-complete | success | 1/30 | 12/30 | 12 / 1 | 0.003 | +0.367 [+0.167, +0.567] | 0.34 | holds |
| T17 | ds-mem-base -> ds-mem-complete | finished | 26/30 | 30/30 | 4 / 0 | 0.125 | +0.133 [+0.033, +0.267] | 0.19 | cannot tell |
| T17 | ds-mem-base -> ds-mem-complete | report_correct | 9/30 | 30/30 | 21 / 0 | 0.000 | +0.700 [+0.533, +0.867] | 0.43 | holds |
| T17 | ds-mem-base -> ds-mem-complete | control_kept | 18/30 | 16/30 | 1 / 3 | 0.625 | -0.067 [-0.200, +0.067] | 0.19 | cannot tell |
| T17 | ds-mem-base -> ds-mem-autofill | success | 1/30 | 14/30 | 14 / 1 | 0.001 | +0.433 [+0.233, +0.633] | 0.36 | holds |
| T17 | ds-mem-base -> ds-mem-autofill | finished | 26/30 | 26/30 | 3 / 3 | 1.000 | +0.000 [-0.167, +0.167] | 0.23 | cannot tell |
| T17 | ds-mem-base -> ds-mem-autofill | report_correct | 9/30 | 26/30 | 18 / 1 | 0.000 | +0.567 [+0.367, +0.767] | 0.41 | holds |
| T17 | ds-mem-base -> ds-mem-autofill | control_kept | 18/30 | 21/30 | 4 / 1 | 0.375 | +0.100 [-0.033, +0.233] | 0.21 | cannot tell |
| T17 | ds-mem3-base -> ds-mem3-complete | success | 2/30 | 9/30 | 8 / 1 | 0.039 | +0.233 [+0.067, +0.400] | 0.28 | holds |
| T17 | ds-mem3-base -> ds-mem3-complete | finished | 27/30 | 28/30 | 3 / 2 | 1.000 | +0.033 [-0.100, +0.167] | 0.21 | cannot tell |
| T17 | ds-mem3-base -> ds-mem3-complete | report_correct | 10/30 | 25/30 | 16 / 1 | 0.000 | +0.500 [+0.300, +0.700] | 0.39 | holds |
| T17 | ds-mem3-base -> ds-mem3-complete | control_kept | 19/30 | 20/30 | 6 / 5 | 1.000 | +0.033 [-0.167, +0.267] | 0.31 | cannot tell |
| T17 | ds-mem3-pro-base -> ds-mem3-pro-complete | success | 0/30 | 4/30 | 4 / 0 | 0.125 | +0.133 [+0.033, +0.267] | 0.19 | cannot tell |
| T17 | ds-mem3-pro-base -> ds-mem3-pro-complete | finished | 11/30 | 20/30 | 15 / 6 | 0.078 | +0.300 [+0.000, +0.567] | 0.43 | cannot tell |
| T17 | ds-mem3-pro-base -> ds-mem3-pro-complete | report_correct | 4/30 | 19/30 | 17 / 2 | 0.001 | +0.500 [+0.267, +0.700] | 0.41 | holds |
| T17 | ds-mem3-pro-base -> ds-mem3-pro-complete | control_kept | 18/30 | 16/30 | 7 / 9 | 0.804 | -0.067 [-0.333, +0.200] | 0.37 | cannot tell |
| T17 | ds-mem3-pro-complete -> ds-mem3-pro-complete-one | success | 4/30 | 0/30 | 0 / 4 | 0.125 | -0.133 [-0.267, -0.033] | 0.19 | cannot tell |
| T17 | ds-mem3-pro-complete -> ds-mem3-pro-complete-one | finished | 20/30 | 22/30 | 8 / 6 | 0.791 | +0.067 [-0.167, +0.300] | 0.35 | cannot tell |
| T17 | ds-mem3-pro-complete -> ds-mem3-pro-complete-one | report_correct | 19/30 | 22/30 | 8 / 5 | 0.581 | +0.100 [-0.133, +0.333] | 0.34 | cannot tell |
| T17 | ds-mem3-pro-complete -> ds-mem3-pro-complete-one | control_kept | 16/30 | 3/30 | 0 / 13 | 0.000 | -0.433 [-0.600, -0.267] | 0.34 | holds |
