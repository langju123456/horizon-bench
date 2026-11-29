# T10 harness vs model: plan (committed before any run)

Three questions: (1) the same model with a better harness, how much better; (2) can a cheaper model with a good
harness match a dearer one with the plain harness, and at what cost per success; (3) what should be done by code
rather than by the model.

**Three harnesses** (rich tools, horizon 60, default context budget):

| harness | what is on | why (each from a paired comparison already in this repo) |
|---|---|---|
| `plain` | nothing | |
| `full` | `tool_hint` + `deadline` | `tool_hint`: kept control 15 → 25/30 on Flash (p = 0.006), late alarms unchanged (+0.02 [-0.06, +0.09]), `reports/deepseek/flash-h60-arms.md`. `deadline`: called finish 0 → 13/30 on held-out seeds (p < 0.001), control unchanged, `reports/deepseek/planning-heldout.md` |
| `full-offload` | `full` + `offload` | **a different division of labour**: the plant's PI loop runs in code every step (`ReactorToolBox.harness_tick`), the agent supervises (sensor choice, setpoint, manual mode, alarms, notes, report) |

Left out of `full`, with the evidence: `guard` (late alarms 0.12 → 0.36, +0.24 [+0.13, +0.35]); `--calls-per-reply 1`
(kept control 13 → 5/30 on held-out seeds, p = 0.039, worse); `todo` / `todo_noremind` (no detectable effect, costs
steps); compaction modes (no detectable effect at n = 10, `summary` costs +85 %); `delegate` (never used);
`auto_handoff` (cost +87 %, no detectable effect on Flash, `reports/t4-subagent/compare.md`).

**Cells**, DeepSeek, thinking disabled, eval split:

| model | plain | full | full-offload | seeds |
|---|---|---|---|---|
| deepseek-flash | `ds-flash-h60` (part 1) | `ds-flash-full` | `ds-flash-full-offload` | indices 0-29 |
| deepseek-v4-pro | `ds-pro-h60` (part 1) | `ds-pro-full` | `ds-pro-full-offload` | indices 0-9 |

qwen3:8b (local, free) is planned for an overnight run with the same three harnesses on indices 0-9; its `plain`
cell is `retest-base`.

**Reported**: a table model x harness (success with Wilson interval, kept control, late alarms, called finish,
report correct, invented events, USD per run, USD per success); paired comparisons full - plain and
full-offload - full per model, Pro - Flash per harness; a cost-vs-success chart; a two-way decomposition (model main
effect, harness main effect, interaction) on the seeds both models share (0-9). That decomposition is the plain
factorial one, in the spirit of Han & Sun ("How good is your harness?", ICML 2026), not their estimator. Only
significant differences are called differences.
