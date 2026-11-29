# T4 subagents: plan (committed before any run)

Question: does handing the session handoff to a subagent with its own context (or having the harness force one)
fix the empty handoffs seen with qwen3:8b ("read the notes after every reset, almost never wrote any"), and what
does it cost?

All cells: DeepSeek Flash, thinking disabled, rich tools, horizon 120 (sessions of 40 steps, so two context
resets), default context budget, eval split, 20 seeds, the shared `ds-*` cap.

| cell | change |
|---|---|
| ds-flash-h120 | none (part 1 ran seeds 0-9; seeds 10-19 are added now) |
| ds-flash-delegate | variant `delegate`: the model may call `delegate(kind, task)`; `handoff` writes the structured note |
| ds-flash-autohandoff | variant `auto_handoff`: the harness runs a handoff subagent 3 steps before each session ends |

Measured, paired by seed against ds-flash-h120: `notes_found_after_reset` (the first `read_notes` after a reset
returned something), `band_after_reset` (share of the 20 steps after each reset with the temperature in band),
kept control, called finish, report correct, late alarms, `delegations` (how often the model chose to delegate),
`sub_tokens` and cost. 20 seeds per cell: binary outcomes are judged by the exact McNemar test (p < 0.05), the rest
with paired bootstrap intervals and no verdict.

Simplification, stated up front: a delegation is one plant step; inside it the subagent's reads all see the plant
at that step.
