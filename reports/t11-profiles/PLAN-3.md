# T11 round 3: which part of qwen3:8b's profile helps Flash (committed before any run)

Round 2 (`PLAN-2.md`, seeds 90-119): qwen3:8b's profile on Flash raised called finish 11/30 -> 30/30 and correct
reports 6/30 -> 14/30 (p = 0.021). That profile has four parts: `loop_detection`, `tool_result_reflection`,
`step_budget_notice` and a `get_alarms` description asking for immediate acknowledgement (the one part that adds
task knowledge). This round takes it apart.

**Cells**, on the same seeds 90-119 so each is paired with both `ds-flash-full-120` (no profile) and
`ds-flash-full-pq-120` (the whole profile); DeepSeek Flash, thinking disabled, horizon 60, harness `full`. Profiles
in `reports/t11-profiles/ablation/`, not in `profiles/`, since they are experiment arms, not model profiles:

| cell | profile | question |
|---|---|---|
| `ds-flash-full-ab-budget` | `step_budget_notice` only | is finishing explained by the step-budget notes alone? |
| `ds-flash-full-ab-reflect` | `tool_result_reflection` only | do correct reports come from the reflection line? |
| `ds-flash-full-ab-no-alarm-text` | the three middleware, without the `get_alarms` description | does the task-knowledge part matter? |

Expectation written down before the runs: called finish comes mostly from `step_budget_notice`; correct reports
need `tool_result_reflection`; the `get_alarms` text matters for late alarms only. Same tests as before (exact
McNemar, p < 0.05; paired bootstrap for the rest). Seeds 90-119 are no longer unseen, so this round attributes the
round 2 effect; it is not a new test of it. Expected cost about $0.6.
