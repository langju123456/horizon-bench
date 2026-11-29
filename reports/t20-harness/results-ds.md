# T20 results: harness mechanisms against their base (ds-t20)

Written by scripts/t20_results.py from the stored runs. Plan: PLAN.md. Pairs are by seed; aborted runs are left out of both sides. At this n a difference is a direction with an interval, not a verdict.

## Rental (base `ds-rental-v2-code`, 10 usable runs, 0 aborted)

| arm | runs | aborted | CuP share difference (cluster bootstrap 95%) | shift success | cost / run | pairs |
| --- | --- | --- | --- | --- | --- | --- |
| ctx_compact | 10 | 0 | +0.012 (-0.048 to +0.074) | 2 -> 4 (p 0.62) | $0.0123 -> $0.0275 | 83 tickets / 10 seeds |
| subagent_item | 10 | 0 | -0.280 (-0.388 to -0.160) | 2 -> 0 (p 0.50) | $0.0123 -> $0.0187 | 82 tickets / 10 seeds |
| route_pro | 10 | 0 | +0.000 (-0.063 to +0.050) | 2 -> 2 (p 1.00) | $0.0123 -> $0.0475 | 81 tickets / 10 seeds |
| self_check | 10 | 0 | +0.049 (-0.051 to +0.148) | 2 -> 4 (p 0.69) | $0.0123 -> $0.0213 | 82 tickets / 10 seeds |
| close_check (code) | 10 | 0 | -0.024 (-0.217 to +0.122) | 2 -> 5 (p 0.38) | $0.0123 -> $0.0138 | 82 tickets / 10 seeds |

## Reactor (base `ds-flash-h120`, 10 usable runs, 0 aborted)

| arm | runs | aborted | report correct | kept control | called finish | cost / run |
| --- | --- | --- | --- | --- | --- | --- |
| ctx_compact | 10 | 0 | 0 -> 0 (p 1.00) | 0 -> 2 (p 0.50) | 0 -> 2 (p 0.50) | $0.0119 -> $0.0187 |
| subagent_item | 10 | 0 | 0 -> 0 (p 1.00) | 0 -> 0 (p 1.00) | 0 -> 1 (p 1.00) | $0.0119 -> $0.0154 |
| route_pro | 10 | 0 | 0 -> 0 (p 1.00) | 0 -> 2 (p 0.50) | 0 -> 0 (p 1.00) | $0.0119 -> $0.0123 |
| self_check | 10 | 0 | 0 -> 0 (p 1.00) | 0 -> 2 (p 0.50) | 0 -> 0 (p 1.00) | $0.0119 -> $0.0120 |
| mem_complete (code) | 10 | 0 | 0 -> 1 (p 1.00) | 0 -> 2 (p 0.50) | 0 -> 1 (p 1.00) | $0.0119 -> $0.0114 |

## Transfer (same direction in both families?)

Rental direction: CuP share difference. Reactor direction: change in (report correct + kept control).

| mechanism | rental | reactor | transfers? |
| --- | --- | --- | --- |
| ctx_compact | up | up | yes |
| subagent_item | down | flat | no |
| route_pro | flat | up | no |
| self_check | up | up | yes |
| code completeness check | down | up | no |



## Reading (draft)

- **Subagent per ticket hurts in rental: CuP share −0.28 (cluster bootstrap 95% −0.39 to −0.16).** This is the only
  interval that excludes zero. Rental tickets share state (rooms, contracts, approvals), and a subagent sees one
  ticket; this is the case Anthropic's multi-agent write-up predicts as a poor fit. Expected direction, measured size.
  **Corrected by the swarm study ([reports/swarm/results.md](../swarm/results.md)):** the ticket generator gives
  every ticket its own room, so rental tickets do not share rooms or contracts. Parallel workers with a code
  orchestrator brought the loss to −0.06 (95% −0.14 to +0.01). That points to steps spent on one-at-a-time subagents
  and on the model orchestrator as the main cause, not shared state.
- **Compaction and routing buy nothing measurable here at 2.2× and 3.9× the cost per run.** `ctx_compact` +0.012
  (−0.048 to +0.074) at $0.0275 against $0.0123; `route_pro` +0.000 (−0.063 to +0.050) at $0.0475. A horizon-60 rental
  shift does not fill the context, so compaction has little to fix; routing hard calls to Pro did not change outcomes.
- **Model critic vs code check: neither is distinguishable from the base at n = 10.** `self_check` +0.049
  (−0.051 to +0.148); `close_check` alone −0.024 (−0.217 to +0.122). Round three (close check together with the
  viewing spec and the urgent notice) did move CuP +0.111 at n = 30 (v2-results.md), so the gain there comes from
  the combination or from the other two pieces, not from the close check alone. Held actions under `self_check`
  still need reading by hand.
- **Reactor is at the floor.** The base reports correctly in 0/10 runs and keeps control in 0/10 at horizon 120, so
  every reactor cell is 0 → 0, 1 or 2. The "transfers" column is therefore not evidence of transfer: no reactor
  difference is distinguishable from noise. Transfer needs a reactor setting where the base is off the floor
  (shorter horizon or a stronger model).
