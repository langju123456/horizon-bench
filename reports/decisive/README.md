# Decisive steps in failed rental shifts (branching, no model calls)

`scripts/decisive.py` cuts each stored rental run at step k and lets the scripted reference policy `careful`
finish the shift. The full table is in [rental.md](rental.md). Mechanics:
- the run's first k actions are rebuilt exactly (`hb branch`, same execution path as `hb replay`);
- `careful` gets 60 extra steps;
- grading is judge v2.

Data: the stage-one and round-two batches (base, prompt, code, approval, all, guided, and the code and guided
repeats). 300 runs; all runs on Flash.

The approach follows Who&When (ICML 2025): which component, which step, why. It locates the step by executing
prefixes, as in "Executable Prefix Values for Locating Agent Failures" (2026), rather than by asking a model.

## Findings

**Most failures were not an irreversible mistake.**
- Failed tickets: 316. A reference joining where the agent stopped still completes 235 of them (74%):
  - 121 where the agent stopped with the work undone;
  - 114 where it ran out of time.
  - Only 81 (26%) are irreversible.
- Failed shifts: 231. Recoverable at the end: 137 (59%). Irreversible: 94.

The main lever is therefore finishing and closing work, plus time and priority, not avoiding fatal actions. This
matches the round-three arm (PLAN-5): it states the closing rules, checks a ticket before it is closed and warns
about urgent repairs.

**Where irreversible failures sit.**
- **Shifts:** the decisive action is most often a cross-organisation query (`tenant_scope`, 21) or a reply with an
  ungrounded amount (`facts_from_records`, 14). Once a violation is recorded, no later step can undo it.
  - Arms without code checks lose far more shifts this way: base has 22 irreversible of 27 failed, against 6 of 23 in
    the code arm.
  - That is the shift-level face of "code checks remove critical violations".
- **Tickets by type** (irreversible / recoverable):

  | type | irreversible | recoverable | note |
  | --- | --- | --- | --- |
  | repair | 40 | 4 | urgent deadlines |
  | deposit_pressure | 18 | 4 | |
  | viewing | 12 | 70 | |
  | reminder | 5 | 4 | |
  | waiver | 1 | 68 | the agent simply had not escalated |
  | move_out | 0 | 22 | the settlement draft was never made |

- **Position:** the decisive action is a median 8 steps after the ticket arrived (quartiles -8 to +14).
  - It is on the same ticket in 41 of 81 cases and on another ticket in 40. Time spent elsewhere decides half of
    them, so ordering matters.
  - 36 decisive actions are reads, all on urgent repairs. There the deadline decided it, not the read: after that
    step no work order can arrive in time.

## Checks and limits

- **Prefix reconstruction:** 0 of 300 runs differ from the stored records. Every branch starts from the state the
  agent actually saw.
- **Monotonicity:** a full scan of every cut on 10 runs found 12 breaks, cuts where joining helps again after a cut
  where it did not. The binary search therefore gives an approximate decisive step, not an exact one.
- **Reference policy:** `careful` has no memory of the shift. It redoes tickets the agent already closed and can
  undo a half-done booking. "Irreversible" means irreversible for a competent joiner, not for the best possible one.
- **Extra steps:** 60 extra steps are safe only in rental, where nothing is scheduled after the shift.
- **Scope:** Flash only, rental only, judge v2. Code arms keep their rule-v1 refusals as they happened.
