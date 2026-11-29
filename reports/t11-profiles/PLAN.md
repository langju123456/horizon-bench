# T11 per-model profiles: plan (committed before any run)

A profile may change only what `src/horizon_bench/profiles/schema.py` allows (prompt suffix, tool descriptions,
excluded tools, tool aliases, five registered middleware, thinking per phase, sampling, context settings, tool-call
limits), resolved harness default -> provider -> provider:model. Profiles are linted: no numbers in prompt text or
tool descriptions, so no seed, step or plant value can be written into them.

**Profiles in this repo, written from failures seen before this plan, not tuned on the seeds below:**

| key | contents | aimed at |
|---|---|---|
| `deepseek` (provider) | `schema_error_feedback` (twice per tool) | malformed calls get the schema back |
| `deepseek:deepseek-flash` | + `pre_finish_check`, `step_budget_notice` | Flash's submitted reports invent events (9 of 26 with the deadline and one call per reply); it leaves finishing to the last steps |
| `ollama:hb-qwen3-8b` | `loop_detection`, `tool_result_reflection`, `step_budget_notice`, a `get_alarms` description that asks for immediate acknowledgement | qwen3:8b's late alarms (0.68 of alarms late), looping reads |

All changes are mechanical except the `get_alarms` description, which adds task knowledge to a tool description.

**Seeds**: eval seed indices 60-89, never run before this plan (part 2 used 30-59 after designing on 0-29).

**Experiment A (profile gain)**, DeepSeek Flash, thinking disabled, horizon 60, harness `full` from T10
(`tool_hint` + `deadline`): `ds-flash-full-90` (indices 60-89) against `ds-flash-full-pf` (the same with
`--profile deepseek:deepseek-flash`).

**Experiment B (profile swap)**: `ds-flash-full-pq` (Flash with the qwen3:8b profile) on indices 60-89; on the local
Mac, qwen3:8b with `full` + its own profile and + the Flash profile, indices 0-9 (same as the T10 qwen cells).

Judged by the exact McNemar test (p < 0.05) for called finish, report correct, no invented events, kept control; the
rest with paired bootstrap intervals. The automatic tuning loop (`hb tune`) is not part of this plan.
