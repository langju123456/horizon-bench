# Eval statistics: what the error bars, power and repeats say about the published comparisons

Source tables: [reanalysis.md](reanalysis.md), written by `scripts/reanalyze.py` (estimators in
`src/horizon_bench/evalstats.py`, tests in `tests/test_evalstats.py`). Method: Evan Miller, "Adding Error Bars to Evals"
(arXiv 2411.00640). It clusters on the unit that was randomised, compares arms through paired differences, and states
how large a difference the design could detect. Cost against quality follows Kapoor et al., "AI Agents That Matter",
and HAL. No model calls; rental grades are judge v2 (PLAN-3).

## Findings

1. **Clustering was not what misled the rental comparisons.** Tickets of one shift are correlated, but only a
   little. The intra-cluster correlation of done-under-policy (CuP) is 0.00–0.17 across the ten rental batches,
   median about 0.05, and the design effects are 0.9–2.3. The stage-one "code checks raise CuP" result fails under
   judge v2 for the measurement reason in PLAN-3, not because tickets were treated as independent. Clustered on the
   seed, code vs base is +0.016 [-0.037, +0.069], p = 0.54.

2. **The rental design cannot see differences of the size we are looking at.** With 30 seeds of about 8 tickets
   each, a paired CuP comparison detects about 7 points (MDE 0.068–0.077, 80% power, alpha 0.05). Every rental arm
   difference under judge v2 is 0.8–1.6 points, so "no effect" means "below 7 points", not "zero". Reaching a 3-point
   MDE needs about six times the seeds (around 170–190 per arm), or harder tickets (finding 4).

3. **One repeat is not enough: the same arm moves more than the arms differ.** Code and guided were each run three
   times on the same seeds.
   - **Per-ticket agreement** across the three repeats is 83–84%. The chance-corrected agreement is only fair to
     moderate: Fleiss kappa 0.27 (code) and 0.44 (guided).
   - **Run level:** the ICC of the run-level CuP share is 0.21 and 0.55.
   - **The same arm moves:** code alone goes 0.876 → 0.940 → 0.913.
   - **The ranking of the two arms flips:** guided - code is +0.012, then -0.036, then -0.063 [-0.119, -0.008].
     Repeat three alone would have reported code significantly better, and the other two repeats contradict it.

   Conclusions are drawn from repeats pooled together, or from pass^k, never from one repeat.

4. **Most tickets do not separate anything.** 254 tickets were seen by at least five runs. 58% of them were passed by
   every run and 1% failed by every run, so only 41% can move a comparison. The hard types are waiver (mean pass rate
   0.47), deposit_pressure (0.69) and viewing (0.73). A sharper benchmark needs more tickets of those kinds and
   difficulty knobs (next: item response theory on these pass rates).

5. **Cost is flat and the most-mechanism arm is dominated.** Cost per run is $0.014–0.016 in every rental arm. `all`
   (prompt rules + code checks + approval) is dominated by seven other arms: it costs the most and does not score
   higher.

6. **Reactor comparisons (one outcome per run, already the right unit).**
   - **T17, the completeness check (`mem_complete`):** the report-correct gain holds in all three sets: Flash on
     seeds 180–209, Flash on fresh seeds 210–239, and Pro. The success gain holds for Flash only; Pro goes 0 → 4/30,
     p = 0.125.
   - **T16, the typed function list:** finished 0 → 7/30 holds, +0.23 [+0.10, +0.40], but that is at the design's
     MDE (0.25).
   - **T16, preemption:** control kept goes 12 → 19/30. McNemar gives p = 0.065 and the bootstrap interval
     [+0.03, +0.43] excludes 0, so it is borderline, not a result.
   - **T17 PLAN-4, Pro with one tool call per reply:** control kept falls 16 → 3/30 (p < 0.001), and report correct
     does not move (19 → 22/30, p = 0.58). Forcing one call per reply costs plant control and buys nothing measurable.

## What changes in how this repo reports

- Rental comparisons are reported clustered on the seed, with the MDE next to the estimate.
- A conclusion about an arm needs the pooled repeats or pass^k, not one batch.
- A power check comes before choosing the number of seeds. The present 30 seeds detect about 7 points of CuP and
  about 0.2–0.4 of a run-level pass rate.
