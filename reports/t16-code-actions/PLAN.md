# T16 JSON actions against code actions on the reactor: plan (committed before any eval run)

**Question**: the same model and harness, one JSON tool call per action against a Python program per action
(`--action-mode code`, `src/horizon_bench/agents/codeact.py`, after CodeAct, Wang et al., ICML 2024). In
published work code actions win on success and need fewer actions because one program chains calls with loops
and variables. Here every tool call is one plant step in both formats, so code cannot save steps; it can save
model round trips, and it can lose by running open loop: a program's calls are chosen before their results are
seen, and a harness notice (the deadline note) reaches the model only when the program ends.

**What a smoke run showed** (dev seeds 0-1, not part of the test): Flash writes programs readily, 4-5 plant
steps per model call; its programs mostly read in loops and print, and neither run called finish.

**Cells** (DeepSeek Flash, thinking disabled, horizon 60, rich tools, harness `full` = `tool_hint` + `deadline`,
eval seed indices 150-179, never run before):

| cell | action format |
|---|---|
| `ds-flash-full-180` | JSON tool calls (as in T10) |
| `ds-flash-code-180` | a Python program per model turn |

**Judged** paired by seed: exact McNemar (p < 0.05) for kept control, called finish, report correct, no
invented events; paired bootstrap for time in band, late alarms, cost per run, steps per model call, tokens.
Also reported for code: programs per run, calls per program, programs that ended in an error. Expected cost
about $0.4.
