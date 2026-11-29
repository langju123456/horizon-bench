# T16 round three: the function list shows argument types (committed before any run)

**Why**: round two (preempt-vs-code.md, preempt-vs-json.md). Preemption fixed what it was built for: late alarms
0.48 -> 0.24 of alarms and time in band +0.06 against plain code actions (both intervals clear of 0), and kept
control 12 -> 19/30 (p = 0.065). But no code-action run has ever submitted a report (0/30 in both rounds, against
10/30 for JSON). The records say why: some runs did call `finish`, at the last step, and every one was refused as
invalid arguments: the report sent as a string, or events with extra fields and no `status`. In code mode the
python tool lists each function's parameter names only (`finish(report)`), while JSON mode gives the model the full
schema of `report`. The model is guessing the shape.

**Change**: `--code-schema` (`LLMConfig.code_schema`, `codeact.shape`): the function list writes each parameter's
type, nested objects and enums included, e.g. `finish(report: {events: [{type: feed_change|...|valve_stuck, step:
int}], status: normal|abnormal, summary?: str})`. Off by default; plain code runs are unchanged.

**Arm**: `ds-flash-code-preempt-schema-180`, Flash, thinking disabled, horizon 60, `tool_hint,deadline`, code
actions with preemption and the typed list, eval seeds 150-179 (the seeds of rounds one and two). Judged against
`ds-flash-code-preempt-180` (isolates the typed list) and `ds-flash-full-180` (JSON): exact McNemar on called
finish (main), report correct, kept control; bootstrap on late alarms, time in band, cost, tokens.

Expected cost about $0.16 (30 runs). Spend before: about $17 of the $25 cap.
