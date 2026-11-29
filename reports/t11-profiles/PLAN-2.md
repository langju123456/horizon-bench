# T11 round 2: fix the Flash profile, check it on unseen seeds (committed before any run)

**What round 1 showed** (`PLAN.md`, eval seed indices 60-89, `flash-profiles.md`):

- The Flash profile (v1: `pre_finish_check` + `step_budget_notice`) made Flash *worse*: called finish 10/30 -> 2/30
  (exact McNemar p = 0.039). The records show why: `step_budget_notice` worked (Flash tried to finish in 28/30
  runs), but `pre_finish_check` held every first finish back and asked for new readings. The first attempts came at
  steps 55-59 of 0-59, so in 26 runs the readings used up the shift and the second finish never came. The two
  middleware conflict in time.
- The qwen3:8b profile on Flash (`loop_detection`, `tool_result_reflection`, `step_budget_notice`, a `get_alarms`
  description) raised called finish 10/30 -> 28/30 (p < 0.001) and cut the late-alarm share by 0.10 [0.035, 0.17].

**The change** (mechanical, no task knowledge): a sixth middleware, `pre_finish_review`. It holds back the first
finish only when the second one still fits (at least one step after this one), asks the model to check each
reported event against the tool results it already has without new readings, and says how many steps are left.
Flash profile v2 = `pre_finish_review` + `step_budget_notice` (plus the provider's `schema_error_feedback`). v1
stays in git history and in the round 1 runs' specs (profile sha `45aaffe8`); `pre_finish_check` is unchanged.

**Seeds**: eval seed indices 90-119, never run before this plan.

**Cells** (DeepSeek Flash, thinking disabled, horizon 60, harness `full` = `tool_hint` + `deadline`):

| cell | profile | why |
|---|---|---|
| `ds-flash-full-120` | none | the base on these seeds |
| `ds-flash-full-pf2` | `deepseek:deepseek-flash` v2 | does the fixed profile help, or at least not hurt? |
| `ds-flash-full-pq-120` | `ollama:hb-qwen3-8b` | does round 1's swap result hold on new seeds? |

Judged as in round 1: exact McNemar (p < 0.05) for called finish, report correct, no invented events, kept control;
the rest with paired bootstrap intervals. Expected cost about $0.6.
