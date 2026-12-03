# Agentic RL on horizon-bench: results so far

Plan and pre-registered metrics: `PLAN.md`. Chinese notes for the reader: none yet (they follow the first full run).

Status: **the pipeline runs end to end (expert data -> SFT -> merged model -> vLLM rollouts against the
environment -> GRPO updates -> weight sync); no full run yet, so no arm comparison is claimed.**

## Smoke runs (Kaggle, 2 x Tesla T4, fp16)

| run | commit | what it showed |
| --- | --- | --- |
| smoke 1 | `1cb5086` | install 5 min; token construction matches TRL's (13/13, 14/14, 15/15 expert turns parse back to the same call; concatenated ids equal the whole-conversation render); base model on 8 eval seeds: 0/16 tickets, **every call `list_tickets`**, all 8 shifts ran out of tokens; SFT out of memory (SDPA math kernel) |
| smoke 2 | `4a95b04` | SFT fixed: 6 steps on 24 shifts in 160 s, peak 5.6 GB; a smoke SFT model (24 shifts, 6 steps) on the same 8 seeds: 0/16 tickets but process reward 0.44 per shift and no tool above 25% of calls; GRPO hung 3 h: the vLLM server (85% of GPU 0) ran out of memory receiving the first weight update |
| smoke-grpo 1 | `f0aff70` | weight sync works (server memory share 0.6); failed at the 5th generation request: TRL asks for `max_completion_length` new tokens at every turn, 4344 + 4096 > 8192 |
| smoke-grpo 2 | `c4967f2` | **GRPO runs**: 7 of 10 steps in the 75-min cap (below) |

Files of smoke-grpo 2: `runs/kaggle-smoke-grpo/` (run summary, one line per episode, GPU samples every 10 s, the
trainer's progress lines).

### smoke-grpo 2: what one GRPO step costs on two T4s

From the smoke SFT model (24 shifts, 6 steps), 2 shifts x 8 rollouts per step, temperature 1.0, tiny stage.

- **About 9 minutes per step** (593, 534, 557, 556, 549, 553, 572 s for steps 1-7).
- **Rollout and training take turns.** Over the GRPO window, GPU 0 (vLLM: generation) was busy (≥ 20% utilisation)
  in 57% of the 10-s samples and GPU 1 (training) in 43%; mean utilisation 56% and 43%. The two shares add up to
  one: while one GPU works the other waits. This is the synchronous loop; asynchronous RL systems overlap the two.
- **Peak memory:** GPU 0 12.6 GB (vLLM pool at 0.6 of 15 GB plus weight-update buffers), GPU 1 10.5 GB.
- **Every group had signal.** 16 groups (shift seeds) of 8 rollouts: none with zero reward spread; median spread
  between a group's best and worst rollout 1.5 (process reward plus share of tickets done).
- Rollouts at temperature 1.0 completed 23 of 254 tickets under policy, and 1 of 128 shifts passed. These are
  training samples of a barely tuned model, not an evaluation.

**Arithmetic for the plan (estimate, not a measurement):** 100 GRPO steps at about 9 minutes is about 15 hours on
two T4s, more than one Kaggle session (12 h) and about half the weekly free quota, before SFT and evaluation.
