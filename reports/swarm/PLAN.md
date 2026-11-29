# Swarm: parallel workers with private workspaces and an optimistic merge (pre-registered)

Written and committed before any paid run. Code: `src/horizon_bench/swarm.py`; tests: `tests/test_swarm.py`;
runs: `scripts/swarm_run.py`; free check: `scripts/swarm_scripted.py` ([scripted.md](scripted.md)).

## Question

T20 measured one subagent per ticket at −0.28 CuP share against the single agent (95% −0.39 to −0.16,
[results-ds.md](../t20-harness/results-ds.md)). In T20 the subagents ran **one at a time** and every subagent call took a
world step, so that loss cannot come from write conflicts. Two causes fit it: steps spent on subagent overhead left
tickets unworked (step starvation), and each subagent lost what the shift had already learned (a fresh context).

A swarm that runs workers **in parallel** attacks the first cause: k workers in one step cost one step. Parallel
workers on one shared state create the problem T20 could not have: two workers acting on the same room, contract or
bill. This plan measures both: does parallel execution recover the T20 loss, and does a workspace-plus-merge
design beat parallel workers on the live state?

## Published designs reused

- Anthropic, [How we built our multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system):
  orchestrator-worker; the lead starts a few subagents (3–5) that work in parallel in their own context windows and
  hand back condensed results; token use explains most of the performance variance; such systems use about 15× the
  tokens of a chat.
- OpenAI [Swarm](https://github.com/openai/swarm) (replaced by the Agents SDK): an agent is instructions plus tools;
  control and results pass by explicit handoff.
- Kimi [Agent Swarm](https://www.kimi.com/en/help/agent/agent-swarm) (PARL): latency is measured in *critical
  steps* (per stage, the slowest sub-agent's steps, summed), not total steps; Kimi reports 3–4.5× fewer critical
  steps than a single agent on wide search.
- MAST, [Why Do Multi-Agent LLM Systems Fail?](https://arxiv.org/abs/2503.13657): 14 failure modes in three
  categories (specification and system design, inter-agent misalignment, task verification). Used to tag failed
  tickets.

## Design

- **Orchestrator (code).** One work item per arrived ticket, oldest first, at most 4 workers at a time. Resources of
  an item: its ticket, its room, its tenant; plus every room, tenant, contract, bill, draft or ticket id a worker
  names in a call.
- **Worker.** T20's ticket subagent: the family system prompt plus the subagent note, the item tools plus
  `submit_result`, at most 14 calls, one call per world step. A worker in step t costs the shift one step however many
  workers run in step t.
- **naive** arm: workers act on the live shared world; their calls interleave step by step.
- **merge** arm: a worker acts on a snapshot taken when it starts; its write calls (including `request_approval`) are
  proposals. On submit the orchestrator commits them as one transaction: (1) version check on every resource the
  worker read or wrote; (2) dry run: replay the writes in order on a copy of the live world, mapping record ids the
  worker got in its snapshot to the ids issued live, and require every replayed result to match what the worker saw.
  Pass: the copy becomes live and the written resources' versions go up. Fail: nothing is applied and the ticket goes
  back to the queue with a new worker on a fresh snapshot (at most 2 retries).
- **Lead (model).** At the end, one model call writes the shift report from the workers' results (`finish`).
- **Budgets.** At most 1.5M tokens per run (no new workers after that); the shift's step horizon as before.
- **Recovery.** A worker whose model call fails three times is ended; its ticket is reported open.

## Checks before any paid run (done)

- Unit tests: two workers book the same room and hour in their snapshots → exactly one booking is committed, the
  other worker conflicts, is retried on fresh state and books the next hour; the same two workers on the live state
  lose the second booking (the rule check denies it) while the worker still reports it resolved; replay maps new ids
  and rejects changed outcomes.
- Careful scripted policy as swarm workers, dev seeds 0–29, no model calls: single agent, naive and merge all reach
  CuP share 1.000; the swarm closes the shift at step 37 against 45 for the single agent. The first version of this
  check found that `request_approval` was not replayed (merge arm 0.942 on 10 seeds); fixed before this plan.

## Arms (paid)

DeepSeek Flash with the base batch's own settings, rental, `rules_code` + `rental_v2`, horizon 60, eval seed indices
0–9, each paired by seed with `ds-rental-v2-code` (the single-agent base T20 used):

| batch | what |
| --- | --- |
| `ds-swarm-naive` | 4 parallel workers on the live state |
| `ds-swarm-merge` | 4 parallel workers on snapshots, optimistic merge |

Budget: at most $1.5 for `ds-swarm-*`, and the DeepSeek total (`ds-*` in the store) stays under $31, leaving room under
the $35 cap for the LLM-judge task running the same night.

## Measures

- Main: CuP share per run, paired by seed, cluster-bootstrap 95% interval (`evalstats`), for merge vs naive, merge vs
  single agent, naive vs single agent.
- Also: shift success; critical steps vs total worker calls; the step the shift closed at; merges, conflicts
  (version / replay), retries, given up; forced returns; tokens and cost per run; MAST tag of every ticket not done
  under policy (rule-based from the judge's rows and the swarm's records; none read by hand unless the results say
  so).

## What counts as a result

- **"Merge fixes the shared-state problem"**: CuP(merge) − CuP(naive) has a cluster-bootstrap interval above zero.
- **"The swarm recovers the T20 loss"**: CuP(merge) − CuP(single) is above −0.12 (the minimum detectable effect at 10
  seeds, scaled from about 0.07 at 30 seeds in [eval-stats](../eval-stats/README.md)) and its interval does not
  overlap T20's −0.39 to −0.16.
- At n = 10 every difference is a direction with an interval. If merge and naive do not differ, the report says the
  live rule checks already prevent most clashes in this family, and says what the conflict counters show.
