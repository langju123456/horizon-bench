# T20 harness mechanism map

For each class of harness mechanism, this map shows what horizon-bench already measured, with links, and what the
T20 variants add.

A "variant" is a run option (`--variant`). Without it the agent sends the same requests as before, so every stored
run replays unchanged. The four T20 variants live in `src/horizon_bench/agents/mechanisms.py` and are wired into
`agents/llm.py`. They are listed in `tools.MECHANISM_VARIANTS` and tested in `tests/test_harness_mechanisms.py`
with a fake model.

| # | class | already measured here | T20 adds |
| --- | --- | --- | --- |
| 1 | **Context management** | rolling window, micro and summary compaction (`compaction.py`, [context-check](../context-check/report.md)); hard session resets in every family | `ctx_compact`: one side call turns old turns into a structured state (open items, facts with record ids, commitments, done items). The state replaces them in-session and is carried across a session reset. System prompt and tools stay byte-identical, so the cached prefix holds |
| 2 | **Memory** | agent notes across resets ([handoff-memory](../handoff-memory/)); T17 report memory: ledger, cited stable ids, completeness check ([t17-report-memory](../t17-report-memory/)) | `ctx_compact`'s carried state is the harness-kept counterpart of the agent's own notes |
| 3 | **Tool interface** | bare vs rich results ([tool-observations](../tool-observations/)); T16 code actions, preemption, typed function list ([t16-code-actions](../t16-code-actions/)) | none |
| 4 | **Planning** | task list `todo` / `todo_noremind`, `deadline` and step-budget notices ([t10-harness-vs-model](../t10-harness-vs-model/), [t11-profiles](../t11-profiles/)) | none |
| 5 | **Subagents** | T4 `delegate` / `auto_handoff`: read-only subagents for the handoff ([t4-subagent](../t4-subagent/compare.md)); T5 controller + supervisor ([t5-multi-agent](../t5-multi-agent/compare.md)) | `subagent_item`: an orchestrator hands each work item to a fresh-context subagent that has that item's tools and can act. Only a validated result comes back. Items come from one interface (`WORK_ITEMS`): rental tickets, reactor alarms |
| 6 | **Verification** | T11 pre-finish check / review middleware; T17 `mem_complete` (code validator before finish); T18 PLAN-5 `close_check` (code validator before a ticket is closed) | `self_check`: a model critic before finish and before an item is closed, with the same hold-once behaviour, but a model judgement in place of a code check |
| 7 | **Permissions / approval** | T18 rules in the prompt, in code, by an approver, refusals with the allowed path ([t18-rental](../t18-rental/)) | none |
| 8 | **Error recovery** | schema-error feedback and loop detection (T11); guided refusals (T18); preemption (T16); crash recovery of three runtimes (T14, [t14-runtime](../t14-runtime/PLAN.md)) | `route_pro` treats a refusal or a malformed call as a signal |
| 9 | **Caching** | provider prefix cache, measured per call (`prefix_cache.py`, [t1-cache](../t1-cache/), [prompt-cache](../prompt-cache/report.md)) | each variant reports its effect on cache-hit share |
| 10 | **Routing** | per-model profiles tuned by `hb tune` (T11), but one model per run | `route_pro`: default model; a signal sends the next calls to a stronger model under a per-run cap. Signals are a refusal or validator send-back, no or a malformed tool call, or a hard ticket category |

## One interface, two families

A mechanism that only works in one family proves little. The T20 variants are written against interfaces, not
against one scenario:
- **Work items** (`mechanisms.WorkItems`): a noun, the argument that names an item, where a subagent starts, which
  tools the orchestrator keeps, and which action closes an item. Rental and reactor are configured.
  - Rental: a ticket; `reply` with outcome `resolved` closes it; the orchestrator keeps only tracking tools.
  - Reactor: an alarm; the orchestrator keeps every tool, because the plant needs control between alarms.
  - Quant has no work items, so `subagent_item` refuses to start there.
- **Completeness validator.** Reactor `mem_complete` and rental `close_check` are the same mechanism. A closed
  item, or a final report, is checked against what it needs before it is accepted, and is sent back at most a fixed
  number of times. `self_check` is the same mechanism with a model in place of the code check, so the T20
  comparison is code check vs model critic, in both families.

## What the code does and does not do yet

- **Steps.** Every model call is counted on the step it serves; a step can hold several (a side call, or a switch
  between orchestrator and subagent, at most 4). Every tool call the environment runs still takes one step, so no
  mechanism gets free time.
- **Event log.** Side calls and subagent turns are logged under their own role. `events.rebuild` reassembles every
  request, and the tests check that.
- **Cost of `route_pro` (open).** The runner prices every step at the run's model. Steps that went to the stronger
  model are marked in `middleware` (`route_pro:<model>:<reason>`), so they can be repriced offline. But the stored
  `cost_usd`, and so the `--budget-usd` cap, is too low until the runner prices a step at the model that answered
  it. That is a two-line change in `runner.py` (record a `model` field; use it in `cost_usd`), outside this
  change's files. `route_pro` must not run until it lands.
- **Command line.** `route_model`, `route_calls` and `route_budget` are `LLMConfig` fields. The stronger model
  defaults to `deepseek-v4-pro`; the command line does not expose the fields yet.
