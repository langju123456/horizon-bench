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

## 2026-12-04 amendment for the free Kaggle run

Recorded before the first formal GRPO update and before inspecting any formal arm score. The original 40-seed analysis stays in the report. The 1,298-example full-shift adapter and the six-update smoke adapter use different training recipes. The formal SFT is the registered 200 expert shifts, two epochs, with the original next-action gate.

- Compute uses free T4 × 2 in fp16. Query the account's consumed and reserved quota before each submission. Use a server-enforced timeout below the smaller of the account balance and the user's 20-hour weekly ceiling, with a margin for teardown. Continue at the next free quota refresh when needed. Measure Kaggle quota time separately from physical device-hours.
- Round 1 targets **20 optimizer updates** at 16 episodes per update, two groups of eight. The smoke completed seven updates in 3,933 seconds. Twenty updates project to 3.12 session-hours before startup, evaluation and checkpointing. A 100-update run would take 15.6 hours before overhead. Use completed kernel outputs every **five updates**. Keep the original total-step scheduler across segments. Restore the adapter, optimizer, scheduler, trainer counters and RNG together. All rounds start from the same gated SFT artifact.
- At update 10 apply the original >80% flat-group stop. Compare greedy mid-checkpoint and SFT on identical **dev** seeds 5000–5031. A pooled CuP difference ≤0 triggers diagnosis in order: frequency of zero total rewards and nonzero terminal CuP, share of flat groups, configured KL coefficient, and tool concentration / repeated identical calls. Look for the mechanism in the system records. Register one justified change with its magnitude and evidence before starting a second round. In the absence of an evidenced change, finish the original round. At most two GRPO rounds. Select the terminal checkpoint under this rule before inspecting confirmatory outcomes. No selection by test scores.
- Preserve the pre-registered greedy evaluation at indices 0–39 (indices 0–7 were already inspected during the smoke). Use disjoint indices **40–599** for the powered comparison, with bit 31 set in both cohorts. Freeze a single primary contrast, GRPO minus SFT. SFT minus base and GRPO minus base are descriptive. Use the same vLLM fp16 decoder, thinking off, 4096 completion tokens including tool responses, 8192 context, deterministic seed, batch policy and judge v2 for every arm.
- Target a 0.15 absolute difference with two-sided alpha 0.05 and 80% nominal power. For seed-level compliant count C, arrived count T, pooled share p = E[C]/E[T], the ratio influence is (C-pT)/E[T]. Each tiny shift has at most three tickets (two initial ticket attempts, at most one viewing follow-up). Under ticket weighting the share C/T lies in [0,1], giving Var(influence) ≤ 3p(1-p)/E[T]. The Cauchy bound on paired-difference variance is ≤ 3/min E[T] even with adverse cross-arm correlation. The 560 confirmatory seeds have 1,102 initial tickets in a CPU-only no-action census, mean 1.968. Actions can add tickets. Use a planning floor of 1.90. The large-sample requirement is ceil((1.960+0.842)^2 × (3/1.90) / 0.15^2) = 551 seeds. 560 allows complete batches. This is a normal approximation for the seed distribution, conditional on the denominator bound, not a finite-sample guarantee. Report observed counts, paired intervals and any shortfall; never count two tickets as two independent seeds.
- For each cohort resample the same seed indices across all arms 10,000 times (seed 0); recalculate each arm's sum(C)/sum(T) and the difference in each draw. Retain zero-ticket seeds. Report percentile 95% intervals and exact paired McNemar for shift success. Report full tool counts, calls per shift (active steps), fraction of generated turns with parsed calls, malformed terminal call markers, termination and return. Keep per-ticket verdicts and per-turn format counters. A successful HTTP/kernel status cannot substitute for a result file or a checkpoint.
