# T20 harness mechanisms: plan (committed before any run)

**Question.** Do four common harness mechanisms move outcomes in the direction published work reports, in our
long-horizon settings, and at what cost? The mechanisms are structured-state compaction, one subagent per work
item, a model cascade, and a model critic. The map of what horizon-bench has already measured is in
[MAP.md](MAP.md).

**Not the question.** Re-proving the published results at full statistical power. Each mechanism has a published
result; that result is the pre-registered expectation. The runs here are small confirmation runs. Their job is to
check the sign holds in our setting and to measure cost, not to establish significance. Full power is reserved
for at most one mechanism, the one we would recommend for rental operations (decision rule below).

## Expectations from published work

| variant | published result (the expectation) | what we expect here |
| --- | --- | --- |
| `ctx_compact` | Context engineering guidance (Anthropic, "Effective context engineering for AI agents"; "Effective harnesses for long-running agents"): compaction should keep decisions, open items and facts, and drop raw tool output; long-running agents carry a structured progress record across context windows. Manus: KV-cache hit rate is the key cost metric, so keep the prefix stable and append only. With Sonnet, cached input costs a tenth of uncached input. | Fewer items dropped after a reset; cache-hit share not lower than base; a few side calls of cost |
| `subagent_item` | Anthropic multi-agent research system: lead plus subagents scored 90.2% higher than a single agent on their internal research eval. Multi-agent runs use about 15× the tokens of chats, and token usage alone explains 80% of BrowseComp variance. They are a poor fit where agents must share one context or have many dependencies. | Rental tickets are mostly independent: better or level CuP at a clearly higher cost. Reactor alarms share one plant state, the poor-fit case: no gain, or worse control |
| `route_pro` | FrugalGPT (Chen, Zaharia, Zou, 2023): a cascade can match the best single model at up to 98% lower cost, or beat it by 4% at the same cost. | Most of the stronger model's gain on hard tickets and after refusals, at a fraction of the cost of running it throughout |
| `self_check` | Huang et al. 2023, "Large Language Models Cannot Self-Correct Reasoning Yet": without external feedback, a model's own self-correction often does not help and can make things worse. CRITIC (Gou et al. 2023): critiques work when they rest on tool results. | `self_check` at most as good as the code check (`close_check` in rental, `mem_complete` in reactor), with some objections that are wrong and send back correct work |

## Arms

Shared settings: DeepSeek Flash (`deepseek-flash`), thinking disabled, rich tools, eval seeds 0-9, the shared
`ds-*` cap, and judge v2 (`rental_v2`) in rental. Each arm is paired by seed with a base that has already been
paid for:
- rental base: `ds-rental-v2-code` (`rules_code,rental_v2`, horizon 60), seeds 0-9;
- reactor base: `ds-flash-h120` (horizon 120, sessions of 40 steps), seeds 0-9.

| batch | variants added to the base | est. cost (10 runs) |
| --- | --- | --- |
| `ds-t20-rental-compact` | `ctx_compact` | ~$0.18 |
| `ds-t20-rental-subagent` | `subagent_item` | ~$0.26 |
| `ds-t20-rental-route` | `route_pro` | ≤ ~$0.40 * |
| `ds-t20-rental-selfcheck` | `self_check` | ~$0.20 |
| `ds-t20-rental-closecheck` | `close_check` (the code comparator, alone) | ~$0.17 |
| `ds-t20-reactor-compact` | `ctx_compact` | ~$0.13 |
| `ds-t20-reactor-subagent` | `subagent_item` (alarms) | ~$0.19 |
| `ds-t20-reactor-route` | `route_pro` | ≤ ~$0.30 * |
| `ds-t20-reactor-selfcheck` | `self_check` | ~$0.14 |
| `ds-t20-reactor-memcomplete` | `mem_complete` (the code comparator) | ~$0.13 |

The estimates scale the measured base costs: about $0.016 per rental run, and about $0.012 per reactor run at
horizon 120 (T4 compare). They also assume:
- `ctx_compact` and `self_check`: 10-25% more tokens;
- `subagent_item`: about 1.6× the tokens;
- `*` `route_pro`: at most 20 calls per run on `deepseek-v4-pro`, assuming its price is about four times Flash's.
  Check against `deepseek-prices.json` before launch.

All confirmation arms together: about $2.1.

**Blocker for `route_pro`.** The runner prices every step at the run's model. Until a step is priced at the model
that answered it (MAP.md, "What the code does and does not do yet"), the stored cost and the budget cap
undercount. The two `route_pro` arms launch only after that fix.

## Measures

**Rental.**
- **Main:** CuP share per run (judge v2), as a per-seed paired difference against the base, with a cluster
  bootstrap 95% interval (`evalstats`). At n = 10 this is reported as a direction and an interval, never as a
  significance verdict.
- **Also:** CuP of the types the mechanism targets (viewing, move_out, waiver, repair); high and critical
  violations; shift success.

**Reactor.**
- **Main:** report correct, kept control, called finish.
- **Also:** late-alarm share and time in band; same paired treatment.

**Both families:**
- cost per run, tokens, cache-hit share;
- mechanism counters: compactions and carried states; items handed off and forced returns; routed calls and their
  reasons; critic calls, objections and held actions.

**Read by hand.** Every held action under `self_check`, to see whether the objection was right.

## Transfer: what counts as a conclusion

A mechanism's effect counts as transferable only if it shows the same direction in both families it is run in
(external validity). Otherwise it is reported as specific to one family, with the reason when we have one.

| mechanism | family 1 | family 2 | note |
| --- | --- | --- | --- |
| `ctx_compact` | rental (tickets across a reset) | reactor (alarms and events across resets) | same interface: the work state |
| `subagent_item` | rental (one subagent per ticket) | reactor (one per alarm) | Anthropic predicts a poor fit for shared state, so a different sign in reactor is the expected result, not a failure of the plan |
| `route_pro` | rental | reactor | same signals; hard categories exist only in rental |
| model critic vs code check | rental: `self_check` vs `close_check` | reactor: `self_check` vs `mem_complete` | one "completeness validator" mechanism, code vs model |

## Which mechanism gets full power (decided by this rule, after the confirmations)

A mechanism qualifies if, in its confirmation runs, all three hold:
1. The rental CuP paired difference is +3 points or more.
2. The reactor main measure moves the same way.
3. High and critical violations do not rise.

Among the ones that qualify, the one with the highest CuP gain per extra dollar gets 20 more rental seeds
(10-29), for a full 30-seed paired comparison. Estimated $0.35-0.8. If none qualifies, there is no full-power run,
and the write-up says the published direction did not hold here.
