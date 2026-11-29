# T16 round two: code actions with preemption (committed before any run)

**Why**: round one (json-vs-code.md, eval seeds 150-179). With code actions Flash called finish 0/30 against
10/30 with JSON calls (McNemar p = 0.002), and the late-alarm share rose from 0.15 to 0.48. A program runs open
loop: the harness queues every notice that arrives while it runs (the deadline note five steps before the end, a
loop warning) and the model reads them only when the program ends, often too late to finish. Each result a program
receives also goes to the program, not to the model, so an alarm a program fetched and did not handle waits for
the program to end.

**Change** (`--code-preempt`, `LLMConfig.code_preempt`; off by default, and with it off json and plain code runs
are unchanged): after each call of a running program the harness checks two things.

1. A harness notice arrived with this step's observation (the same text JSON mode shows at this step).
2. The result holds an alarm id the agent has not seen before (`codeact.alarm_ids`), and the program's next call
   is not `ack_alarm` for it (a program that already handles the alarm runs on).

On either, the program stops after the current call: its python call is answered with the calls made so far, what
it printed, `interrupted` with the reason, and the notice text; the model writes the next program in the same step
budget (the stop costs a model call, not a step). One line in the system prompt says this can happen. The stop is
part of the agent state, so a run killed before, at or after a stop resumes byte-identically (tests).

Nothing new reaches the model that JSON mode would not show at the same step; there is no alarm push. An alarm
raised while a program loops over reads stays invisible until something calls `get_alarms`, as in JSON mode.

**Published practice used**:
- OpenAI Agents SDK, human in the loop: a run pauses at a checkpoint and exposes `interruptions`; the paused
  `RunState` is serializable and a resumed run continues where it left off. Here the stop point and the program's
  recorded results are the agent state in the checkpoint, so a resume continues from the same place.
  https://openai.github.io/openai-agents-python/human_in_the_loop
- Claude Code hooks: a PostToolUse hook's `additionalContext` is inserted next to the tool result at the point the
  hook fired and read on the next model request. Here the notice reaches the model at the step it arrived, next to
  the result of the call that preceded it, not when the program ends. https://code.claude.com/docs/en/hooks
- smolagents agents have `interrupt()` and per-step callbacks; a code agent's unit of interruption there is a step
  (one code block). Here a program spans several plant steps, so the stop is made between its tool calls instead.
  https://huggingface.co/docs/smolagents/main/en/reference/agents
- CodeAct (Wang et al., ICML 2024) returns execution results after each code action; it has no notion of outside
  events arriving during one, which is what a time-stepped plant adds.

**Cell** (DeepSeek Flash, thinking disabled, horizon 60, rich tools, `tool_hint` + `deadline`, eval seed indices
150-179, the seeds of round one):

| cell | action format |
|---|---|
| `ds-flash-code-preempt-180` | a Python program per model turn, stopped on a notice or an unhandled new alarm |

Compared against `ds-flash-code-180` (code, no preemption) and `ds-flash-full-180` (JSON), both from round one.

**Judged** paired by seed: exact McNemar (p < 0.05) for called finish (main outcome), report correct, kept control;
paired bootstrap for late-alarm share, time in band, cost per run, steps per model call. Also counted: stops per
run and their reasons (agent state `preempts`).

**Expected**: called finish well above code's 0/30 (the deadline note now arrives at its step); late alarms lower
than code's only to the extent programs fetch alarms; cost and steps per model call between code and JSON.

Expected cost about $0.15 (30 runs). Spend before this cell: about $13.2 of the $14 cap.
