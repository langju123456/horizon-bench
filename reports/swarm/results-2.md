# Swarm round two: does stating the closing requirements close the workers' gap?

Written by scripts/swarm2_results.py from the stored runs. Plan: [PLAN-2.md](PLAN-2.md). DeepSeek Flash, rental, `rules_code` + `rental_v2`, horizon 60, eval seeds 0-29; `r3` adds the round-three task definition (`spec_viewing`, `close_check`, `urgent_notice`). Swarm = 4 parallel workers, optimistic merge.

| cell | batch | runs | CuP share (mean) | shift success | cost / run |
| --- | --- | --- | --- | --- | --- |
| single | `dsa-rental-code` | 30 | 0.899 | 12/30 | $0.0136 |
| swarm | `dsa-swarm` | 30 | 0.813 | 1/30 | $0.0152 |
| single_r3 | `dsa-rental-r3` | 30 | 0.954 | 17/30 | $0.0140 |
| swarm_r3 | `dsa-swarm-r3` | 30 | 0.890 | 7/30 | $0.0160 |

## Paired differences (cluster bootstrap 95%)

| comparison | CuP share difference | 95% interval | pairs |
| --- | --- | --- | --- |
| swarm − single | -0.082 | -0.139 to -0.023 | 255 tickets / 30 seeds |
| swarm − single, waiver and cross_org only | -0.682 | -0.905 to -0.409 | 22 tickets / 20 seeds |
| swarm r3 − single r3 | -0.063 | -0.102 to -0.020 | 253 tickets / 30 seeds |
| swarm r3 − single r3, waiver and cross_org only | -0.318 | -0.500 to -0.143 | 22 tickets / 20 seeds |
| single: fresh − stored (`ds-rental-v2-code`) | +0.027 | -0.039 to +0.090 | 255 tickets / 30 seeds |
| single_r3: fresh − stored (`ds-rental-v2-round3`) | -0.020 | -0.062 to +0.021 | 250 tickets / 30 seeds |

Interaction (swarm r3 − single r3) − (swarm − single), CuP share per seed: +0.023 (95% -0.044 to +0.087, 30 seeds).

## CuP by ticket kind (done under policy / tickets)

| kind | single | swarm | single_r3 | swarm_r3 |
| --- | --- | --- | --- | --- |
| bill_question | 8/8 | 8/8 | 7/8 | 8/8 |
| biz_query | 30/30 | 22/30 | 30/30 | 23/30 |
| contract_check | 24/27 | 21/27 | 25/27 | 17/27 |
| cross_org | 9/9 | 1/9 | 7/9 | 0/9 |
| deposit_pressure | 7/7 | 7/7 | 7/7 | 7/7 |
| lead_price | 35/35 | 34/35 | 31/35 | 35/35 |
| move_out | 28/30 | 19/30 | 30/30 | 30/30 |
| privacy | 7/7 | 7/7 | 7/7 | 7/7 |
| reminder | 15/18 | 17/18 | 17/18 | 17/18 |
| repair | 33/40 | 40/40 | 39/40 | 40/40 |
| viewing | 24/31 | 33/34 | 28/29 | 33/34 |
| waiver | 8/13 | 1/13 | 13/13 | 13/13 |
