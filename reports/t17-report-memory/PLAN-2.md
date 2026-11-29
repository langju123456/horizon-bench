# T17 round two: completeness check and autofill on top of the ledger (committed before any run)

**Why**: round one (breakdown.md, memory.md). Only the harness-kept ledger moved report correct (9 to 24 of 30,
McNemar p < 0.001). Every event missed in the base had its alarm in a get_alarms result the agent received. In the
ledger arm, 11 of the 12 events still missed were entries of the ledger the agent had been shown: it did not copy
them into the report. Citing a step number from memory (`mem_cite`) made misses worse: the agent deleted events it
could not place.

Published practice says the same thing. OpenAI's evidence-review cookbook (Agents SDK, memory and compaction): memory
is not a fact store, findings cite stable document ids from a manifest, and a stronger design adds a programmatic
check that every finding has a valid id. Anthropic's long-running harness keeps progress in structured files rather
than in the model. So round two keeps the ledger and adds the two moves that make the record, not the model, own the
facts.

**Arms**, each against `ds-mem-ledger` (round one, same seeds) and against `ds-mem-base`:

| cell | variants added to the base | what it is |
|---|---|---|
| `ds-mem-complete` | `mem_complete` | ledger shown; each event may give `alarm_id`; a finish that leaves a ledger alarm uncited is sent back with the missing entries, at most twice, only when a step is left |
| `ds-mem-autofill` | `mem_autofill` | ledger shown; at finish the harness adds every ledger entry the report does not cover (same alarm_id, or same type within 5 steps); the agent writes the rest |

**Base, seeds, judging**: as PLAN.md (Flash, horizon 60, `tool_hint,deadline`, profile `ablation:budget`, eval seed
indices 180-209, exact McNemar p < 0.05 for report correct as the main outcome, finished, no invented events, kept
control; bootstrap for cost). Bar: report correct 28/30.

**What each answers**: `complete`, whether a check that names what is missing closes the copy gap while the model
still writes every event; `autofill`, the ceiling when the record supplies the facts: what is left is events never
in the ledger (alarm not seen, or evidence only in a tool's own error) and claims the model adds.

Expected cost about $0.4 (60 runs). Spend before: about $12.8 of the $14 cap.

## Correction, after the run (2026-11-29)

The "Why" above overstates the copy gap. Of the 12 events the ledger arm missed, 9 belong to the 3 runs that never
submitted a report (every true event counts as missed there); in submitted reports it missed 3. Also, in both round
two arms the harness never sent a report back and autofill never added an event: every event the model wrote
already carried an `alarm_id`. What moved report correct is the `alarm_id` field and the instruction to cite ledger
ids; the check and the autofill were a safety net that did not fire. See breakdown.md and memory-2-vs-*.md.
