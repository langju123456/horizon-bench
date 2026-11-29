# DeepSeek on the reactor: plan (committed before any run)

Same harness, same eval seeds as the qwen3:8b runs (eval salt `bd19da65…`), a hosted model instead of a local one.
The question behind all cells: **which harness choices depend on the model?** qwen3:8b lost control in 6 of 10 runs
at horizon 60 with rich tools [corrected, see below], and the lever retest found that a tool-feedback hint and an action guard fixed part
of that. If a stronger model does not need those levers, they belong in a per-model profile, not in the harness.

> Correction (2026-11-29, after the runs): this paragraph first said "lost control in 10 of 10 runs". The stored
> verdicts of `retest-base` say 6 of 10 lost control and 4 kept it (`reports/retest/PLAN.md` had it right). The
> cells, seeds and decision rules below were not affected.

All cells: `--policy llm --base-url https://api.deepseek.com --tools rich --split eval`, temperature 0 (the repo
default, kept for comparability with qwen; DeepSeek ignores it in thinking mode), thinking switched **explicitly**
(DeepSeek turns it on by default). Batch names start with `ds-`. Prices are DeepSeek's peak rates in
`~/.horizon-bench/deepseek-prices.json` (input miss, output, input cache hit per 1M tokens), so costs are an upper
bound; the runs start on a Sunday (Beijing time), which DeepSeek bills at off-peak rates.

| cell | model | thinking | horizon | context | lever | seeds |
|---|---|---|---|---|---|---|
| ds-flash-h60 | deepseek-flash | disabled | 60 | default (8000 est. tokens, keep 24) | — | 30 |
| ds-flash-guard | deepseek-flash | disabled | 60 | default | guard | 30 |
| ds-flash-tool | deepseek-flash | disabled | 60 | default | tool_hint | 30 |
| ds-flash-h120 | deepseek-flash | disabled | 120 | default | — | 10 |
| ds-flash-keep24 | deepseek-flash | disabled | 120 | 4000, keep 24 | — | 10 |
| ds-flash-keep8 | deepseek-flash | disabled | 120 | 4000, keep 8 | — | 10 |
| ds-flash-think | deepseek-flash | enabled (max 8192 output tokens per call) | 60 | default | — | 10 |
| ds-pro-h60 | deepseek-v4-pro | disabled | 60 | default | — | 10 |
| ds-flash-handoff | deepseek-flash | disabled | 12 | annual_handoff, handoff_full, unicode | — | 2 (public dev) |

## Questions and how each is judged

1. **Model.** Does Flash keep control where qwen3:8b did not? `ds-flash-h60` against `retest-base` on the same 10
   seeds, `ds-flash-h120` against the rich h120 runs of `qwen3-8b-nothink`.
2. **Levers per model.** Do `guard` and `tool_hint` still move success on Flash? 30 paired seeds against
   `ds-flash-h60`. A pass/fail move counts only when the exact McNemar test on the discordant seeds gives p < 0.05;
   otherwise the result is "cannot tell at this n". If Flash passes nearly every seed without levers, the levers
   cannot show a gain and the finding is that the lever is model-specific.
3. **Context trimming and the prompt cache.** With a 4000-token budget the harness trims often. Each trim rewrites
   the prefix the provider cached, so the next call pays the miss price. Measured: cache-hit share, cost, tokens and
   success, `ds-flash-keep24` and `ds-flash-keep8` against `ds-flash-h120`. Expectation from the qwen latency
   measurement (keep 8 trims less often): keep 8 has a higher hit share and lower cost; success is reported, not
   assumed.
4. **Thinking.** `ds-flash-think` against `ds-flash-h60`: success, cost, latency. Reasoning tokens count as
   output, so this cell raises the per-call output cap from 1024 to 8192; a cut-off reasoning trace would
   otherwise end the reply without a tool call.
5. **Model size.** `ds-pro-h60` against `ds-flash-h60`.
6. **Annual handoff.** Flash on the two public dev tasks. Two runs: descriptive only.

Also reported for every DeepSeek cell: `steps_per_call`. Flash sends several tool calls in one reply (the smoke run
used 4 model calls for 20 steps); every call after the first in a reply was chosen before the model saw the result
of the previous one.

## Budget and stopping

Cap: $14 over all `ds-*` batches, smoke runs included, enforced by `hb run --budget-usd 14 --budget-prefix ds-`
before each run starts (the store sums the cost of every stored step, finished or not). Runs already in flight can
finish past the cap; with three parallel cells that is at most three runs. Nothing here is re-run with
`--overwrite`, so no spent step disappears from the sum.

## What is not claimed

Ten seeds per side tell a 0.4 → 0.7 change apart only at about 42 seeds per arm (`hb power --p-base 0.4 --p-arm
0.7`); cells with 10 seeds are descriptive unless the difference is large. The eval seeds are the same 10 (or 30)
for every cell; nothing was tuned on them.

Cap raised from $14 to $25 on 2026-11-29 by Lang Ju (at $13.16 spent), for the rental and quant families, the
T16 preemption arm and T17's confirmation batch. Same mechanism: `--budget-usd 25 --budget-prefix ds-`.
