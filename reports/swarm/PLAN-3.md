# Swarm round three: do workers recover when they are handed what the shift taught? (committed before any paid run)

## Why

Round two ([reading-2.md](reading-2.md)): with the round-three task definition the swarm still loses −0.063 CuP
share to the single agent (95% −0.102 to −0.020). The loss sits in kinds whose requirement the task does not state:
questions about another organisation's data (workers 0/9, single agent 7/9) and business-figure questions (workers
23/30 against 30/30; a call refused by a rule on 15 of 30 worker tickets against 1 of 30 for the single agent, 7
wrong answers). The single agent works the whole shift in one context and sees every earlier refusal and outcome;
each worker starts from the system prompt. The hypothesis written in round two, untested: what the shift taught the
single agent does not reach the workers.

## Change

Variant `swarm_lessons` (`swarm.Swarm`, `scripts/swarm_run.py --lessons`): the orchestrator (code) keeps up to 12
short notes from the shift and puts them in each new worker's first message:

- a refusal a worker met: "`<tool>` was refused: `<the rule's message>`";
- its fix, when the same worker's next call of that tool worked: "... the call that then worked: `<tool>(<args>)`";
- each closed ticket: "a `<category>` ticket was closed as `<outcome>`: `<summary>`".

Notes come only from what workers received; nothing is taken from the grader or the true state.

## Cell

`dsa-swarm-lessons`: 4 parallel workers, optimistic merge, settings and seeds from `ds-rental-v2-round3` (as
`dsa-swarm-r3`) plus `swarm_lessons`; DeepSeek Flash, eval seeds 0-29.

## Measured (`scripts/swarm3_results.py` -> `results-3.md`)

CuP share paired by seed and ticket (cluster bootstrap): lessons − swarm r3 (all kinds; waiver and cross-org; biz
query), lessons − single r3; per-kind table.

## Predictions

- Business-figure questions improve (23/30 -> at least 27/30): the refusal and its fix are exactly what a note
  carries.
- Cross-organisation questions change little (0/9 -> at most 3/9): nothing is refused there, so a note exists only
  if some worker refuses first. If they do recover, the closed-ticket notes carried it.
- Overall: lessons − swarm r3 positive; lessons − single r3 interval including 0. If neither moves, the round-two
  hypothesis is wrong and the workers' loss comes from how they are briefed, not from what they do not know.

Cost about $0.5 (30 swarm runs), inside the $10 cap over `dsa-*`.
