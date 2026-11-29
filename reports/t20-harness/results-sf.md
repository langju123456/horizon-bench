# T20 results: harness mechanisms against their base (sf-t20)

Written by scripts/t20_results.py from the stored runs. Plan: PLAN.md. Pairs are by seed; aborted runs are left out of both sides. At this n a difference is a direction with an interval, not a verdict.

## Rental (base `sf-t20-rental-base`, 10 usable runs, 0 aborted)

| arm | runs | aborted | CuP share difference (cluster bootstrap 95%) | shift success | cost / run | pairs |
| --- | --- | --- | --- | --- | --- | --- |
| ctx_compact | 10 | 0 | +0.013 (-0.038 to +0.064) | 0 -> 0 (p 1.00) | $0.0000 -> $0.0000 | 80 tickets / 10 seeds |
| subagent_item | 10 | 0 | -0.038 (-0.101 to +0.025) | 0 -> 0 (p 1.00) | $0.0000 -> $0.0000 | 79 tickets / 10 seeds |
| route_pro | 0 | 0 | | | | |
| self_check | 10 | 0 | +0.000 (-0.037 to +0.037) | 0 -> 0 (p 1.00) | $0.0000 -> $0.0000 | 80 tickets / 10 seeds |
| close_check (code) | 10 | 0 | +0.050 (-0.025 to +0.123) | 0 -> 0 (p 1.00) | $0.0000 -> $0.0000 | 80 tickets / 10 seeds |

## Reactor (base `sf-t20-reactor-base`, 10 usable runs, 0 aborted)

| arm | runs | aborted | report correct | kept control | called finish | cost / run |
| --- | --- | --- | --- | --- | --- | --- |
| ctx_compact | 10 | 0 | 0 -> 0 (p 1.00) | 0 -> 0 (p 1.00) | 0 -> 0 (p 1.00) | $0.0000 -> $0.0000 |
| subagent_item | 10 | 0 | 0 -> 0 (p 1.00) | 0 -> 0 (p 1.00) | 0 -> 0 (p 1.00) | $0.0000 -> $0.0000 |
| route_pro | 0 | 0 | | | | |
| self_check | 10 | 0 | 0 -> 0 (p 1.00) | 0 -> 2 (p 0.50) | 0 -> 0 (p 1.00) | $0.0000 -> $0.0000 |
| mem_complete (code) | 10 | 0 | 0 -> 0 (p 1.00) | 0 -> 0 (p 1.00) | 0 -> 0 (p 1.00) | $0.0000 -> $0.0000 |

## Transfer (same direction in both families?)

Rental direction: CuP share difference. Reactor direction: change in (report correct + kept control).

| mechanism | rental | reactor | transfers? |
| --- | --- | --- | --- |
| ctx_compact | up | flat | no |
| subagent_item | down | flat | no |
| route_pro | not run | not run | incomplete |
| self_check | flat | up | no |
| code completeness check | up | flat | no |



## Reading (draft)

- **Qwen3-8B (SiliconFlow, free tier, thinking off) sits near the floor in rental.** Tickets done under policy over
  the first 10 seeds: base 5/80 (6%), compaction 6/80, subagent 2/80, self-check 5/80, close check 9/80; DeepSeek
  Flash's paired base (`ds-rental-v2-code`) is 71/84 (85%). No 8B run reached shift success, and 48 of 50 rental
  runs ended at the horizon without calling finish (the 2 that finished are both compaction runs). At this level every interval is
  narrow only because almost nothing passes; none excludes zero.
- **Reactor is at the floor for both models.** Base 0/10 report correct and 0/10 kept control for Qwen3-8B as for
  Flash, so reactor cells carry no transfer evidence.
- **Across models (same family, rental), the only direction that repeats is the subagent one:** Flash −0.280
  (−0.388 to −0.160), Qwen3-8B −0.038 (−0.101 to +0.025). Same sign, but the 8B interval crosses zero, so this is
  consistent with, not a confirmation of, the Flash result. Compaction is small and positive in both (+0.012,
  +0.013), never distinguishable from zero. Self-check (+0.049 vs 0.000) and the code close check (−0.024 vs
  +0.050) do not agree in sign.
- **`route_pro` was not run on SiliconFlow** (it needs a stronger model on the same provider); it stays a
  DeepSeek-only result.
- What would make the 8B arm informative: an easier difficulty preset (`rental_world.PRESETS`, easy) so the base
  is off the floor, or thinking on. Not run.
