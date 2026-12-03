# Agentic RL on horizon-bench: SFT warm-up, then GRPO (plan, pre-registered, not run)

**Question.** Can reinforcement learning against the rental environment teach a small model the decisions that
supervised fine-tuning alone did not? The SFT loop (`reports/sft-loop`) taught Qwen3-1.7B the tool-call format
(replies with a call 0.24 → 1.00) but no decisions: 0 of 79 tickets completed under policy, and 95% of its calls
were `list_tickets`. This plan trains the same model with SFT and then GRPO, and compares three arms on the same
eval seeds.

Everything below is fixed before any run. Changes after a run starts are written down as deviations, with the
reason.

## What others found first

- **TRL's Wordle example** (TRL docs, "OpenEnv" page), same base model Qwen3-1.7B: base 0/30 games won, SFT 10/30,
  SFT + GRPO 20/30, greedy play, one run per arm. Two SFT runs of the same recipe won 10 and 13, so about ±3 is
  noise. 150 GRPO steps took about 2 h 15 min on one A100 80GB. This is the recipe followed here: SFT first, then
  GRPO through `GRPOTrainer(environment_factory=...)`.
- **Why SFT first.** GRPO compares the rollouts of one group (same task, several samples). If every rollout of a
  group scores the same, the group gives no gradient. The base model completes nothing on full shifts, so GRPO
  from the base model would see mostly flat groups.
- **RAGEN** (arXiv 2504.20073) names a multi-turn RL failure, the "Echo Trap": the policy settles on one repeated
  answer and reward variance collapses. The `list_tickets` collapse after SFT is the same shape of failure, so the
  tool-call distribution is a primary metric here, not a diagnostic.

## Task: short shifts first

A full rental shift is 60 steps with 6-9k tokens of context per step, too long for a first run on two T4s.
Training starts on a short shift and lengthens only after the short one works.

| stage | tickets | conflict | impossible | horizon | expert (`careful`) on dev seeds 0-99 |
| --- | --- | --- | --- | --- | --- |
| tiny | 2 | 0.1 | 0 | 16 | 100/100 shifts, median 14 calls, `list_tickets` 36% of calls |
| small | 3 | 0.1 | 0 | 20 | 100/100 shifts, median 17 calls |
| easy (existing preset) | 5 | 0.1 | 0 | 60 | 8/8 (`reports/rl-env`) |

This plan runs **tiny** only. Small and easy follow with the same scripts if tiny works.
Variants: `rules_code` (code checks refuse rule-breaking actions) and `rental_v2`, as in the paid DeepSeek arms.

## One conversation format for SFT, GRPO and eval

`src/horizon_bench/trl_env.py` defines the environment class handed to TRL. The same class produces the SFT
data and runs the evaluation, so the three stages see the same conversation:

- **Prompt:** the family's system prompt for the shift, then one user message, "Session 1 of 1 starts at step 0.
  The shift begins now." Thinking is off through the chat template (`enable_thinking=False`).
- **Tools:** one public method per horizon-bench tool; every call is one environment step, including calls with
  bad arguments, which the environment answers as an error (as in the benchmark). The tool list rendered into the
  prompt is the toolbox's own JSON schema, not one derived from Python type hints, so nested arguments such as
  `finish(report)` keep their structure. This needs a two-line override in a `GRPOTrainer` subclass
  (`_env_tools`), recorded as a deviation from TRL's default path.
- **Tool results:** `{"step": s, "result": ...}` as in `LLMAgent`, with runner warnings and notices on the next
  line. Chinese text is written as is (`unicode`), not `\u` escapes, which cost several tokens per character.
- **End of episode:** `finish` ends the agent's part; a reply with no tool call ends it too, and the rest of the
  shift then passes with no action; so does running out of completion tokens.
- **Reward** (`get_reward`): the episode's process reward (potential-based shaping from `process_reward`, which
  sums to Φ(end) − Φ(start)) plus the share of tickets done under policy (`terminal="cup"`). Computed from the
  world's record and judge v2, never from the model's text.

Token sequences for SFT are built with TRL's own chat-template helpers (TRL replaces Qwen3's template with its
prefix-preserving training template for multi-turn runs), so an SFT example is token for token what GRPO would
see for the same actions.

## Arms

| arm | model |
| --- | --- |
| base | `Qwen/Qwen3-1.7B`, fp16, thinking off |
| SFT | base + LoRA SFT on expert shifts, merged |
| SFT+GRPO | SFT + LoRA GRPO, merged |

All arms are evaluated with vLLM, greedy decoding, the same `max_completion_length` (4096 tokens of model output
plus tool results), on **eval seeds 0-39** of the tiny stage (eval seeds have bit 31 set and are never used for
training).

## SFT

- **Data:** the `careful` expert on dev seeds 0-199 of the tiny stage, driven through the class above. After its
  `finish`, the expert's last turn is a short plain reply, so the model learns to stop.
- **Majority-class fix:** the first `list_tickets` of a shift is always a training target; each later one (the
  expert polling the queue) is kept with probability 1/3 (seeded); every other turn is kept. The dropped turns stay in the context, they just carry no loss.
- **Training:** plain PyTorch loop (`scripts/rl/sft_torch.py`), LoRA r 16, alpha 32, on all linear layers;
  learning rate 1e-4, 2 epochs, batch 1, fp16 autocast with a gradient scaler (T4 has no bf16), gradient
  checkpointing. The output head runs only at target positions, which the SFT loop showed is what keeps memory
  down.
- **Held-out steps:** dev seeds 1000-1029, for next-action accuracy.

## Gate before GRPO

GRPO runs only if the SFT model, on held-out expert steps whose target is **not** `list_tickets`, names the
expert's tool at least half the time (tool-name accuracy ≥ 0.5). The SFT loop's model scored 3 of 80 there. If the
gate fails: one more round of SFT with 2 more epochs; if it fails again, stop and report.

## GRPO

- TRL 1.19.0, `GRPOTrainer` with `environment_factory`, starting from the merged SFT model with a new LoRA
  (r 16, alpha 32, all linear layers).
- Group size 8; 2 shifts per step (16 rollouts); `per_device_train_batch_size` 1, gradient accumulation 16;
  learning rate 1e-5; `beta` 0 (no KL term, TRL's default); temperature 1.0; 100 steps.
- Training seeds: dev 2000 onward (disjoint from SFT and held-out seeds).
- vLLM in server mode on GPU 0, training on GPU 1.
- **Early stop:** if, over steps 1-10, more than 80% of groups have zero reward spread (no signal), stop and go
  back to SFT or to an easier stage.

## Metrics (pre-registered)

Per arm, on the 40 eval seeds:
1. **CuP share:** tickets done under policy / tickets (judge v2). Primary.
2. **Shift success.**
3. **Tool-call distribution:** share of each tool. A tool above 60% of calls is flagged as collapse.
4. **Process reward:** mean episode return.
5. How episodes end: `finish`, no-call reply, out of tokens, horizon; malformed calls.
6. **Training time** of each stage in GPU hours.

During GRPO, per step: mean reward and the share of groups with zero reward spread.
Offline, on the held-out expert steps: next-action accuracy (tool name; tool and arguments), split into
`list_tickets` and other targets.

**What will be claimed.** Paired differences between arms per seed, with a cluster bootstrap over seeds (95%) for
CuP share and McNemar for shift success. Only differences whose interval excludes zero are claimed. 40 seeds ×
2 tickets is 80 tickets; differences below about 15 points are not claimed from this run. Results are reported
whatever they are.

## Compute and order

Kaggle, GPU T4 × 2 (about 30 GPU hours a week, at most 12 hours per session), pushed from the user's Mac through
mac-bridge. Nothing runs on the Mac's GPU.

1. **Smoke (one kernel):** install, self-checks (SFT token sequences equal TRL's own construction), base eval on 8
   seeds, 20 SFT steps, 10 GRPO steps. Writes timings and memory. If 100 GRPO steps would not fit the week's
   quota, the user decides whether to rent a GPU by the hour.
2. **SFT** on the full data, gate, and base + SFT eval.
3. **GRPO** 100 steps, then SFT+GRPO eval and the comparison.
4. Then the small stage, then easy; after that a new family, an ads experiment desk, with its own plan.

## Limits stated up front

One small model, one short scenario, a simulator rather than a business system, one run per arm. The conversation
format here differs from `LLMAgent`'s in two ways (no context trimming or sessions, which a 16-step shift does not
need; unescaped Chinese), so numbers here are not comparable with the full-shift arms of `reports/sft-loop`.

## Sources

- TRL documentation, OpenEnv / `environment_factory` / Wordle results: https://huggingface.co/docs/trl/en/openenv
- DeepSeekMath (Shao et al. 2024), GRPO, §4.1: https://arxiv.org/abs/2402.03300
- RAGEN (Wang et al. 2025), Echo Trap: https://arxiv.org/abs/2504.20073
- `reports/sft-loop/README.md`, `reports/rl-env/README.md` in this repository

## Deviations (written before the first full run)

1. **2026-12-03, compute.** Smoke run 1 on Kaggle (commit `1cb5086`) stopped at SFT: out of GPU memory in the
   backward pass (SDPA fell back to the math kernel; fixed in `4a95b04` by repeating the KV heads). The second smoke
   run then waited in Kaggle's GPU queue for over 2 hours while a CPU-only probe kernel ran at once. The user chose
   to rent GPUs by the hour: one machine with 2 × RTX 4090 (24 GB), driven over SSH from the Mac
   (`scripts/rl/box.sh`). Same scripts, same arms, same seeds. Two settings change with the hardware:
   - precision bf16 instead of fp16 (the 4090 supports bf16; no loss scaling needed);
   - the same split of work: vLLM on GPU 0, training on GPU 1.
2. **Compute ledger added to the metrics.** Per GRPO run: wall time split into rollout (generation, tool calls,
   reward) and the rest of each step (forward, backward, weight sync); seconds per step; GPU utilisation every
   10 s; share of groups with zero reward spread. Large agentic-RL runs are budgeted on these figures (a group with
   no reward spread is compute spent for no gradient), so they are reported whatever the scale here.
3. **Next after tiny/small/easy** (not part of this plan's claims): the same environment under verl on 2-4 GPUs, its
   throughput against TRL's, and a written estimate of how time and cost scale with model size and GPU count.
