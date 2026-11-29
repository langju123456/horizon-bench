# Swarm check with the careful scripted policy (no model calls)

Dev seeds 0-29, rental, rules_code + rental_v2, horizon 60, at most 4 workers in parallel. CuP share = tickets done under policy / tickets, mean over seeds.

| arm | CuP share (mean) | min | shift closed at step (mean) | critical steps (mean) | worker calls (mean) |
| --- | --- | --- | --- | --- | --- |
| single | 1.000 | 1.000 | 45.2 | — | — |
| naive | 1.000 | 1.000 | 37.2 | 24.7 | 39.4 |
| merge | 1.000 | 1.000 | 37.5 | 25.1 | 39.9 |

Merge arm: 253 merges, 4 conflicts, 4 retries, 0 given up.

The single agent works one ticket at a time and closes the shift when no ticket is left; the swarm runs up to four workers at once, so its shift closes earlier and its critical steps (steps with at least one worker active) are fewer than its worker calls. A first version of this check found a merge bug: request_approval was not replayed, so approved repair orders were lost on commit (merge arm 0.942 on seeds 0-9); it is replayed now.
