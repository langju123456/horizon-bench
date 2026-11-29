# DeepSeek, part 2: levers chosen from Flash's own failures (plan written after part 1's first results)

Written on 2026-11-29 around 11:40 (Beijing), after these part-1 results and before any part-2 run on eval seed
indices 30-59:

- `ds-flash-h60` (30 eval seeds, thinking off): 0/30 runs called `finish`; 15/30 kept control.
- `ds-flash-think`: 6/10 called `finish`. `ds-pro-h60`: 0/10 called `finish`, 0/10 kept control.
- In `eval002` Flash sent five sensor reads in one reply while the temperature fell from 179.5 to 174.6 degC,
  and moved the valve first at step 49. Every tool call costs a step, so a reply of five reads costs five steps
  before the model sees any of them. DeepSeek ignores `parallel_tool_calls: false` (three replayed requests).

The levers below were designed from what those runs showed, on eval seeds 0-29. **Seed indices 0-29 are
therefore not a fair test of them.** Every part-2 cell, and the base `ds-flash-h60`, runs 60 seeds: indices
0-29 ("design" half) and 30-59 ("held-out" half, not looked at before this plan). Conclusions come from the
held-out half; the design half is reported next to it.

| cell | lever | why |
|---|---|---|
| ds-flash-todo | `todo_write` / `todo_read`, the list put back after a reset or trim, reminder after 15 quiet steps | T2: a run forgets the report |
| ds-flash-todo-noremind | the same without the reminder | is the reminder what matters, or the list |
| ds-flash-deadline | one notice when 5 steps are left | the cheapest fix for "never calls finish" |
| ds-flash-one | `--calls-per-reply 1`: the first call runs, the rest are answered NOT RUN and take no step | closed-loop control |
| ds-flash-one-deadline | both | |

All: deepseek-flash, thinking disabled, rich tools, horizon 60, same prices, cap and rules as PLAN.md.

Compaction (T3), 10 eval seeds, horizon 120, context budget 4000 estimated tokens, keep 24:
`ds-flash-micro`, `ds-flash-summary` and `ds-flash-nocompact` (budget 1,000,000, never compacts) against
`ds-flash-keep24` (the window, part 1). These modes were specified before part 1 (T3); only the cells are new.
Ten seeds at horizon 120 are descriptive: cache-hit share, cost, tokens, report correctness, control.

## Judged by

The exact McNemar test on the held-out half, p < 0.05, for `finished`, `control_kept`, `report_correct` and
`success`; numeric metrics (time in band, late-alarm share, steps per call, steps spent on `todo_*`, tokens,
cost) with a paired bootstrap interval and no verdict. Files: `planning-heldout.md`, `calls-per-reply-heldout.md`,
`planning-reminder-heldout.md`, `calls-per-reply-deadline-heldout.md`, and the same names with `-design` for
indices 0-29.
