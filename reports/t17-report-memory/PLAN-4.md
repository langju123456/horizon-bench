# T17 round four: Pro submits its report (committed before any run)

**Why** (round three, memory-3-pro.md): on fresh seeds the completeness arm moved Pro's correct reports 4 -> 19/30,
and in submitted reports it missed one event; the gap is 10 runs that never submitted. Those runs end at the
horizon still reading sensors and moving valves, with no `finish` attempted. Pro makes about 20 model calls in a
60-step shift, so about three tool calls per reply: the step-budget notes arrive while the rest of a reply's calls
still run. On Flash the same pattern was fixed by running one call per reply (DeepSeek round, 13/30 -> 26/30 called
finish). This is a model-layer (profile) change, not a memory one.

**Arm**: `ds-mem3-pro-complete-one` = Pro, thinking disabled, `tool_hint,deadline,mem_complete`, profile
`ablation:budget`, `--calls-per-reply 1`, eval seeds 210-239. Judged against `ds-mem3-pro-complete`: exact McNemar on
called finish (main) and report correct; cost (one call per reply means more model calls per shift).

Expected cost about $1.5-2 (30 Pro runs at up to three times the calls). Spend before: about $19 of the $25 cap.
