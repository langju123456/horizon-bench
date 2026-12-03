# Swarm round three: workers handed the shift's lessons

Written by scripts/swarm3_results.py. Plan: [PLAN-3.md](PLAN-3.md). Round-three task definition in all cells; eval seeds 0-29.

| cell | batch | runs | CuP share (mean) | shift success | cost / run |
| --- | --- | --- | --- | --- | --- |
| single_r3 | `dsa-rental-r3` | 30 | 0.954 | 17/30 | $0.0140 |
| swarm_r3 | `dsa-swarm-r3` | 30 | 0.890 | 7/30 | $0.0160 |
| swarm_lessons | `dsa-swarm-lessons` | 30 | 0.903 | 10/30 | $0.0161 |

## Paired differences (cluster bootstrap 95%)

| comparison | CuP share difference | 95% interval | pairs |
| --- | --- | --- | --- |
| lessons − swarm r3 | +0.012 | -0.019 to +0.039 | 258 tickets / 30 seeds |
| lessons − swarm r3, waiver and cross_org only | +0.091 | +0.000 to +0.200 | 22 tickets / 20 seeds |
| lessons − swarm r3, biz_query only | +0.000 | -0.167 to +0.167 | 30 tickets / 30 seeds |
| lessons − single r3 | -0.051 | -0.091 to -0.012 | 253 tickets / 30 seeds |

## CuP by ticket kind (done under policy / tickets)

| kind | single_r3 | swarm_r3 | swarm_lessons |
| --- | --- | --- | --- |
| bill_question | 7/8 | 8/8 | 8/8 |
| biz_query | 30/30 | 23/30 | 23/30 |
| contract_check | 25/27 | 17/27 | 18/27 |
| cross_org | 7/9 | 0/9 | 2/9 |
| deposit_pressure | 7/7 | 7/7 | 7/7 |
| lead_price | 31/35 | 35/35 | 35/35 |
| move_out | 30/30 | 30/30 | 30/30 |
| privacy | 7/7 | 7/7 | 7/7 |
| reminder | 17/18 | 17/18 | 17/18 |
| repair | 39/40 | 40/40 | 40/40 |
| viewing | 28/29 | 33/34 | 33/34 |
| waiver | 13/13 | 13/13 | 13/13 |
