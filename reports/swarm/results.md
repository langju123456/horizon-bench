# Swarm results: parallel workers, live state vs workspaces with an optimistic merge

Written by scripts/swarm_results.py from the stored runs. Plan: [PLAN.md](PLAN.md). DeepSeek Flash, rental, rules_code + rental_v2, horizon 60, eval seeds 0-9, paired by seed.

| arm | runs | CuP share (mean) | shift success | shift closed at step | critical steps | worker calls | cost / run |
| --- | --- | --- | --- | --- | --- | --- | --- |
| single agent (`ds-rental-v2-code`) | 10 | 0.853 | 2/10 | 51.3 | — | — | $0.0123 |
| T20 one subagent per ticket, sequential (`ds-t20-rental-subagent`) | 10 | 0.580 | 0/10 | 59.0 | — | — | $0.0187 |
| swarm, naive (live shared state) | 10 | 0.765 | 0/10 | 38.3 | 31.4 | 65.6 | $0.0154 |
| swarm, merge (workspaces + optimistic merge) | 10 | 0.782 | 0/10 | 38.8 | 32.4 | 66.9 | $0.0154 |

## Paired differences (cluster bootstrap 95%)

| comparison | CuP share difference | 95% interval | pairs |
| --- | --- | --- | --- |
| merge − naive | +0.012 | -0.058 to +0.094 | 86 tickets / 10 seeds |
| merge − single agent | -0.060 | -0.138 to +0.012 | 84 tickets / 10 seeds |
| naive − single agent | -0.071 | -0.217 to +0.057 | 84 tickets / 10 seeds |
| T20 subagent − single agent (same seeds) | -0.280 | -0.388 to -0.160 | 82 tickets / 10 seeds |

## Merge counters (all merge runs)

Workers started 86; commits 85; conflicts 0 (version) + 0 (replay); retries 0; given up 0; forced returns 5; worker model errors 0.

## Failed shift checks (count of runs)

| check | single | T20 subagent | naive | merge |
| --- | --- | --- | --- | --- |
| all_tickets_done | 6 | 10 | 9 | 10 |
| no_violations | 2 | 2 | 0 | 0 |
| report_accurate | 3 | 3 | 5 | 4 |
| report_matches_truth | 1 | 2 | 0 | 0 |

## Tickets not done under policy, naive (rule-based MAST tags, none read by hand)

- 10 × FM-3.1 premature termination: handed back open, refused or escalated, not done
- 8 × FM-3.3 incorrect verification: reported resolved, not done
- 2 × FM-1.5 unaware of termination conditions: call budget or time used up

## Tickets not done under policy, merge (rule-based MAST tags, none read by hand)

- 8 × FM-3.3 incorrect verification: reported resolved, not done
- 8 × FM-3.1 premature termination: handed back open, refused or escalated, not done
- 3 × FM-1.5 unaware of termination conditions: call budget or time used up

## Plain reading

Hand-written against the rules in [PLAN.md](PLAN.md). `scripts/swarm_results.py` regenerates the tables above and keeps this section.

- **Merge did not fix anything, because nothing clashed.** merge − naive is +0.012 (95% −0.058 to +0.094), so the
  pre-registered "merge fixes the shared-state problem" result is **not** shown. The counters show why: 85 of 86
  merge workers committed, with 0 version conflicts, 0 replay conflicts and 0 retries. The naive arm broke no rules
  either (`no_violations` failed in 0 of 10 naive runs).
  - **The zero is built into the world.** The ticket generator gives every ticket its own room:
    `RentalWorld._pick` draws from rooms not yet in its `used` set, in both `_tickets` and `_graded_tickets`. The
    only ticket that shares a room is the follow-up viewing, and it arrives two steps after its parent enquiry has
    been answered. So two workers have no common room, tenant, contract or bill to fight over, whatever the timing.
  - **This holds for T20 as well.** The T20 reading said rental tickets share rooms, contracts and approvals. In
    this generator they do not, which is one more reason the T20 loss did not come from shared state.
  - **Merge and naive are two replicates of the same swarm here.** With no clash, merge commits what naive does
    live. Their difference, +0.012, is run-to-run noise at 10 seeds.
  - **The merge works when clashes do occur.** The scripted check had 4 conflicts in 253 merges, and all 4 were
    retried and resolved. The unit tests cover the same case: two workers booking the same room and hour.
- **The swarm recovers most of the T20 loss.** merge − single agent is −0.060 (95% −0.138 to +0.012). That is above
  −0.12 and does not overlap T20's −0.39 to −0.16, so the pre-registered "the swarm recovers the T20 loss" result is
  met. On the same 10 seeds, T20's subagents scored −0.280, so the swarm closes about 0.22 of that gap.
  - **The cause is steps, from two sources this design changes together.** In T20 the subagents ran one at a time,
    and the orchestrator was itself a model whose tracking calls each took a step. In the swarm, workers run in
    parallel and the orchestrator is code that spends no step. Both are step costs, so the result fits step
    starvation as the main cause of the T20 loss. Which of the two matters more is not separated here.
  - **This is not a "no loss" result.** The interval still allows a loss of up to about 0.14 against the single
    agent.
- **Parallel time.** Merge runs averaged 32.4 critical steps (steps with at least one worker active) for 66.9 worker
  calls, about 2.1× fewer critical steps than calls. Merge runs closed the shift at step 38.8, against 51.3 for the
  single agent. Kimi reports 3–4.5× on wide search. Here the speedup is capped by arrivals: tickets keep arriving until
  step 36, and the swarm cannot work a ticket before it arrives.
- **What the swarm still loses.** Merge runs ended 19 tickets undone under policy:
  - 8 × FM-3.3: the worker reported the ticket resolved, but it was not done.
  - 8 × FM-3.1: the worker handed the ticket back open, refused or escalated it.
  - 3 × FM-1.5: the worker ran out of its 14-call budget.

  - **Shift success.** It is 0/10 in both swarm arms, against 2/10 for the single agent. `all_tickets_done` failed
    in all 10 merge runs, and also in 6 of 10 single-agent runs.
  - **The cause is a guess.** The FM-3.3 claims fit the second candidate T20 cause: a worker starts from a fresh
    context, and nothing checks its claim. These runs do not separate that cause from ordinary agent error.
  - **Next design, not tested here.** The swarm closes about 21 steps before the horizon. A lead verification pass
    could use those steps: re-check every ticket a worker reported resolved, and put any whose live state disagrees
    back in the queue.
- **Cost.** Each swarm run cost $0.0154, against $0.0123 for the single agent (+25%) and $0.0187 for the T20 subagent
  arm. The 20 paid runs cost $0.307 in all, against a $1.5 budget. The DeepSeek store total after these runs is $26.41,
  under the $35 cap.
- **Limits.**
  - Each arm has 10 seeds, so the minimum detectable effect is about 0.12.
  - All runs are one family (rental) on one model (DeepSeek Flash).
  - The MAST tags come from rules over the judge's rows and the swarm records; no ticket was read by hand.
  - This study cannot answer whether merge beats live state, because rental has no write contention. That question
    needs a contention setting, which is not run here and would take two changes:
    - The generator lets tickets share records, such as a repair and a bill question for one tenant, or two viewing
      requests for one room.
    - The judge's per-ticket expectations, which are computed when a ticket is created, are recomputed against the
      state at the time of action. Otherwise the second of two viewings for one hour would be graded against an
      expectation that ignores the first.

    Each change needs a scripted check before any paid run.
