# Agentic RL smoke runs · memory, context and weight sync

These early runs diagnosed failures before the formal comparisons. Both 20-step experiments are now complete.
For measured outcomes, see the [tiny report](../grpo/report.md), [two-round comparison and CPU audit](../grpo-r2/report.md)
and [training architecture](../../README.md). The [original plan](PLAN.md) and the [commit map](../grpo-commit-map.md)
explain the historical run IDs.

## Smoke runs (Kaggle, 2 x Tesla T4, fp16)

| run | commit | what it showed |
| --- | --- | --- |
| smoke 1 | `1cb5086` | install 5 min; token construction matches TRL's (13/13, 14/14, 15/15 expert turns parse back to the same call; concatenated ids equal the whole-conversation render); base model on 8 eval seeds: 0/16 tickets, **every call `list_tickets`**, all 8 shifts ran out of tokens; SFT out of memory (SDPA math kernel) |
| smoke 2 | `4a95b04` | SFT fixed: 6 steps on 24 shifts in 160 s, peak 5.6 GB; a smoke SFT model (24 shifts, 6 steps) on the same 8 seeds: 0/16 tickets but process reward 0.44 per shift and no tool above 25% of calls; GRPO hung 3 h: the vLLM server (85% of GPU 0) ran out of memory receiving the first weight update |
| smoke-grpo 1 | `f0aff70` | weight sync works (server memory share 0.6); failed at the 5th generation request: TRL asks for `max_completion_length` new tokens at every turn, 4344 + 4096 > 8192 |
| smoke-grpo 2 | `c4967f2` | **GRPO runs**: 7 of 10 steps in the 75-min cap (below) |

[Smoke run summary](../grpo/raw/smoke/smoke-grpo.json) · [Trainer log](../grpo/raw/smoke/grpo.log) · [Episode log](../grpo/raw/smoke/smoke_grpo_episodes.jsonl)

### smoke-grpo 2: what one GRPO step costs on two T4s

From the smoke SFT model (24 shifts, 6 steps), 2 shifts x 8 rollouts per step, temperature 1.0, tiny stage.

- **About 9 minutes per step** (593, 534, 557, 556, 549, 553, 572 s for steps 1-7).
- **Rollout and training take turns.** Over the GRPO window, GPU 0 (vLLM: generation) was busy (≥ 20% utilisation)
  in 57% of the 10-s samples and GPU 1 (training) in 43%; mean utilisation 56% and 43%. These samples summarize the early synchronous run. The formal [timing study](../grpo-r2/report.md) measures elapsed time inside the trainer, a different quantity.
- **Peak memory:** GPU 0 12.6 GB (vLLM pool at 0.6 of 15 GB plus weight-update buffers), GPU 1 10.5 GB.
- **Every group had signal.** 16 groups (shift seeds) of 8 rollouts: none with zero reward spread; median spread
  between a group's best and worst rollout 1.5 (process reward plus share of tickets done).
- Rollouts at temperature 1.0 completed 23 of 254 tickets under policy, and 1 of 128 shifts passed. These are
  training samples of a barely tuned model, not an evaluation.
