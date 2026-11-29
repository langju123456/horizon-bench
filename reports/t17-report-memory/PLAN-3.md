# T17 round three: does the completeness arm hold on fresh seeds and on a second model? (committed before any run)

**Why**: `ds-mem-complete` reached 30/30 reports correct on eval seed indices 180-209, the seeds it was chosen on.
30/30 only bounds the failure rate below about 1 in 10 (rule of three), and it is one model. Round three reruns the
base and the completeness arm on seeds never run before, with Flash and with Pro.

| cell | model | variants | seeds |
|---|---|---|---|
| `ds-mem3-base` | deepseek-flash, thinking disabled | `tool_hint,deadline` | eval 210-239 |
| `ds-mem3-complete` | deepseek-flash, thinking disabled | `tool_hint,deadline,mem_complete` | eval 210-239 |
| `ds-mem3-pro-base` | deepseek-v4-pro, thinking disabled | `tool_hint,deadline` | eval 210-239 |
| `ds-mem3-pro-complete` | deepseek-v4-pro, thinking disabled | `tool_hint,deadline,mem_complete` | eval 210-239 |

All with profile `ablation:budget` (`step_budget_notice`), horizon 60, rich tools, as PLAN.md.

**Judged**: complete against base within each model, paired by seed, exact McNemar p < 0.05 on report correct
(main), finished, no invented events, kept control, success; bootstrap on cost. Against the bar: report correct
28/30 or better counts as meeting it on these seeds. Also counted: finishes the harness sent back (round two: none).

Expected cost about $1.6 (120 runs). Spend before: $13.16 of the cap, now $25.
