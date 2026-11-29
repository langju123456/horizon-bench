# Multi-model calibration on free quotas (committed before any run, 2026-11-29)

**Why.** The eval-stats reanalysis found that 30 seeds detect only about 7 points of CuP. It also found that more
than half of the rental tickets are passed by every run. The difficulty calibration found 32% of items
informative.

Two questions only our own benchmark can answer:
1. Does it separate stronger from weaker models?
2. Which tickets carry that information?

The method is not ours to invent. tinyBenchmarks (Maia Polo et al., 2024) shows that items chosen with IRT from
models already evaluated estimate other models within about 2%. So we spend many models × few runs, not one model ×
many runs.

**Models and budgets.** All are free quota or voucher. DeepSeek's paid cap ($25) is not touched.

| source | models | seeds | why |
| --- | --- | --- | --- |
| stored | DeepSeek Flash (`ds-rental-v2-code`) | 0-29 | anchor, already paid |
| Bailian free quota (1M tokens per model, stops when used up) | qwen3.8-27b, qwen3.5-35b-a3b, deepseek-v4.1-flash, deepseek-v4-pro-0813 | 0-3 | different sizes and families; about 200k tokens per run fits 4 runs |
| SiliconFlow free models | the free small models the account lists (checked with `/v1/models` and the balance before and after one run) | 0-29 | the weak end of the scale, with enough runs for a CI |

**Settings, the same for every model:** rental family, `rules_code,rental_v2`, horizon 60, rich tools, thinking
off. Thinking is turned off with `--thinking disabled` for DeepSeek and `--extra-body '{"enable_thinking": false}'`
for Qwen3 on Bailian. Batch prefixes are `bl-` and `sf-`, so they never count against the `ds-` cap.

**Measures:**
- **Per model:** CuP share with a seed-clustered 95% interval, shift success, and cost (tokens).
- **Discrimination:** rank order of models. The test is whether the Flash anchor and the weakest model differ beyond
  their intervals.
- **Per ticket template:** pass rate across models (difficulty) and its spread across models (discrimination).
- **Informative set:** the tickets that carry the separation. `rl_items`' informative-density selection is
  re-checked with the new models.

**Not claimed.** With 4 runs per Bailian model, those models are placed on the scale only roughly. Their role is to
make the item statistics from more models possible, not to rank them precisely.
