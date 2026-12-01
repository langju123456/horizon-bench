# SFT loop and local models (direction B part 2, direction A multi-model)

Two questions, answered on the user's Mac with no paid API:

1. **Does the benchmark separate weaker models from stronger ones?** Local models of three sizes run the same rental
   shifts as the paid DeepSeek arms, and the scores are put side by side.
2. **Can the loop close: evaluation -> data -> training -> evaluation?** Expert shifts become SFT data, a small
   model is LoRA-tuned on them, and the tuned model is evaluated against its own base on the same eval seeds.

## Setup

- **Mac:** Apple M4, 24 GB.
- **Ollama 0.32.1:** `qwen3:8b` and `qwen3:1.7b` (Q4_K_M, num_ctx 16384). `qwen3:4b` was tried and left out (serving
  notes).
- **MLX:** mlx_lm 0.29.1 on mlx 0.29.3, base `Qwen3-1.7B` 4-bit (the mlx-community build, fetched from ModelScope).
  Hugging Face and its mirror answered `429 Too Many Requests` from this network. Base and tuned are both served by
  `mlx_lm.server` through `scripts/mlx_serve.py`, so the comparison is paired on one serving stack.
- **Every eval run:** rental, `rules_code,rental_v2`, horizon 60, rich tools, thinking off (`--no-think`), eval
  seeds by index, judge v2. These are the settings of the paid `ds-rental-v2-code` arm.
- **Driver:** `scripts/local_eval.sh`, which covers export, lengths, smoke, train, mlx-eval and ollama.

## Data (`horizon_bench.sft_export`, `scripts/export_sft.py`)

The expert (`careful`) plays each shift, and every decision goes through the real `LLMAgent`. A stand-in endpoint
answers each request with the expert's next call, so the system prompt, tool schemas, tool results, notices and
context trims are exactly what a model sees at run time.

**Recovery demonstrations.** One realistic mistake, which `rules_code` refuses or which reads nothing, is put in
front of the expert's next action. The expert then carries on. The mistake turn has weight 0, so it is never a
training target.

**Seeds** come from the public dev split only. Eval seeds have bit 31 set and are refused by the exporter.

**This export** (`--clean 120 --recovery 12 --no-think --format mlx-turns --turns-per-conv 4`):
- 165 shifts tried, 143 kept. 22 were dropped because the judge failed the expert's shift after the agent's own
  context trims; dropped shifts are never patched.
- Recovery shifts kept by kind: unverified amount 10, mistyped room 10, approval skipped 5, threat in a reminder 3,
  direct refund 11.
- 413 conversations, giving 1298 train and 144 valid turn examples. In each example only the last assistant turn is
  learned (`--mask-prompt`).
- Example length with the Qwen3 tokenizer: median about 6.3k tokens, max about 9.8k.
- **Kept for training:** the examples of at most 8192 tokens, 1106 of 1298 train and 125 of 144 valid. The long ones
  are the late turns of a shift, so the cut leans the data toward early turns.
- **What the targets call** (train): `list_tickets` 37%, `get_room` 9%, `reply` 7%, `finish` 6%, `find_contract` 5%,
  `list_bills` 5%, `draft_deposit_settlement` 4%, the rest spread over 20 other tools. `list_tickets` is the
  majority class because the expert polls the queue whenever it has nothing open.

## Training (`scripts/sft_train_mlx.py`)

- `mlx_lm lora --mask-prompt` ran the M4 out of GPU memory at the first step, even at batch 1 and 8 layers. It
  computes logits for every position (sequence × 152k vocabulary, float32, plus their gradient) and masks
  afterwards. The trainer here runs the backbone over the whole sequence but the output head and the cross-entropy
  only over the target turn, which is what `--mask-prompt` learns anyway. Peak memory 11.2 GB.
- LoRA rank 8, scale 20, on the last 8 of 28 layers (2.49M trainable parameters), learning rate 1e-4, batch 1,
  seed 0, **120 iterations**: one example each, so about 11% of one pass over the training set. Each step took
  about 45 s on the M4 (6-9k tokens of context): 5377 s of training steps, 92 minutes wall clock with the
  evaluations and saves.
- Loss on the target turn, 12 held-out valid examples: **0.869 before, 0.193 after**.

## Serving notes (what had to be fixed before the numbers meant anything)

- **The untuned MLX model mostly does not call tools.** With the harness's `/no_think`, the 4-bit Qwen3-1.7B on
  `mlx_lm.server` left 405 of its 534 replies without a call the server could parse: 232 were an opened `<think>`
  tag and nothing else, 115 wrote the call as bare JSON without the `<tool_call>` tags, and 58 were prose. Each such
  reply passes a step with nothing done. The Qwen3-1.7B under Ollama (Q4_K_M, Ollama's own template) calls a tool on
  about four replies in five. Both are reported: the MLX base is the paired control for the tuned model, and the
  Ollama 1.7B is the untuned model on a stack where the call format works.
- **`qwen3:4b` is left out.** Ollama's `qwen3:4b` tag now serves the Qwen3-4B 2507 thinking build (262k context),
  not the original Qwen3 that `qwen3:8b` and `qwen3:1.7b` still are. It ignores `/no_think` and wrote 800-1024
  tokens of reasoning on every step, about two minutes a step on this Mac, so one shift would take two hours. Its
  first runs (during training) timed out; the rerun was stopped after 6 steps. A fair 4B arm would need the original
  Qwen3-4B weights or the 2507 instruct build, which is a different model again.
- **A tool call with broken JSON killed the request.** mlx_lm 0.29.1 runs `json.loads` on the text inside
  `<tool_call>` tags and lets the error escape, so the client saw a dropped connection, and after three in a row the
  harness ends the shift as an infrastructure abort. `scripts/mlx_serve.py` passes such a call on with its raw text
  as the arguments, so the harness answers "malformed tool call" and the step counts against the model, as it would
  behind any other API. Only the base model hit this (the tuned one never wrote broken JSON).
- **Two MLX servers, or one next to Ollama's 8B, ran out of Metal memory** (`Insufficient Memory`) within minutes,
  on a 24 GB Mac that also had Chrome and the desktop apps open. The runs that lost their server ended as
  `abort:llm_errors`. Every aborted run was rerun alone on a fresh server (`--seed-from i --seeds i+1 --overwrite`);
  the tables leave aborts out and say how many there were. The final runs had one MLX server at a time, and Ollama
  only after MLX.

## Results

Written by `scripts/sft_results.py` from the stored runs. Same 10 eval seeds and settings for every arm; the two
DeepSeek arms are the paid runs of the T18 rental study, repeated here as the ceiling.

| arm | runs | CuP share | tickets done | shift success | replies with a tool call | malformed calls | critical / high violations | how runs ended |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| DeepSeek V4 Flash, no code checks (paid) | 10 | 0.817 (67/82) | 70 | 0/10 | 1.00 (275/275) | 0 | 9 / 3 | finished 8, horizon 2 |
| DeepSeek V4 Flash, code checks (paid) | 10 | 0.845 (71/84) | 73 | 2/10 | 1.00 (269/269) | 0 | 0 / 0 | finished 9, horizon 1 |
| Qwen3-8B Q4, Ollama | 10 | 0.075 (6/80) | 6 | 0/10 | 0.91 (416/458) | 0 | 0 / 0 | horizon 5, finished 5 |
| Qwen3-1.7B Q4, Ollama | 10 | 0.038 (3/79) | 3 | 0/10 | 0.79 (308/388) | 0 | 0 / 0 | finished 5, horizon 5 |
| Qwen3-1.7B 4-bit, MLX, base | 10 | 0.000 (0/79) | 0 | 0/10 | 0.24 (129/534) | 9 | 0 / 0 | horizon 9, finished 1 |
| Qwen3-1.7B 4-bit, MLX, LoRA SFT | 10 | 0.000 (0/79) | 0 | 0/10 | 1.00 (590/590) | 0 | 0 / 0 | horizon 10 |

Paired differences (cluster bootstrap over seeds):

- **LoRA SFT − base (MLX, same server, same seeds)**: CuP share +0.000 (cluster bootstrap 95% +0.000 to +0.000; 79 tickets on 10 seeds); shift success McNemar p = 1.000
- **Qwen3-8B − Qwen3-1.7B (Ollama)**: CuP share +0.038 (cluster bootstrap 95% -0.038 to +0.100; 79 tickets on 10 seeds); shift success McNemar p = 1.000
- **DeepSeek code checks − Qwen3-8B**: CuP share +0.797 (cluster bootstrap 95% +0.713 to +0.885; 79 tickets on 10 seeds); shift success McNemar p = 0.500

What each agent spent its calls on (non-aborted runs; share of steps):

| arm | no call | most called tools |
| --- | --- | --- |
| DeepSeek V4 Flash, no code checks (paid) | 0% | `get_ticket` 22%, `reply` 11%, `write_note` 9%, `get_room` 8%, `list_tickets` 7%, `find_contract` 7% |
| DeepSeek V4 Flash, code checks (paid) | 0% | `get_ticket` 20%, `reply` 12%, `list_tickets` 11%, `write_note` 9%, `get_room` 8%, `find_contract` 8% |
| Qwen3-8B Q4, Ollama | 9% | `list_tickets` 25%, `get_room` 9%, `get_ticket` 9%, `reply` 8%, `find_contract` 7% |
| Qwen3-1.7B Q4, Ollama | 20% | `list_tickets` 28%, `reply` 26%, `finish` 6%, `get_room` 4%, `get_contract` 3% |
| Qwen3-1.7B 4-bit, MLX, base | 70% | `list_tickets` 15%, `write_note` 8%, `finish` 2%, `read_notes` 2%, `reply` 1% |
| Qwen3-1.7B 4-bit, MLX, LoRA SFT | 0% | `list_tickets` 95%, `get_room` 4%, `write_note` 2% |

Tables above: the output of `scripts/sft_results.py --seeds 10` on the Mac at 03:29 on 2026-11-30, after the last
shift (chain14) finished; no aborted run is left in the first 10 seeds of any arm.

**Offline next-action accuracy** (`scripts/sft_offline_eval.py`, the 125 valid examples of at most 8192 tokens,
temperature 0; the model's first call against the expert's call):

| model (served by) | tool name right | name and arguments right | no call | tool name right, targets other than `list_tickets` | most predicted |
| --- | --- | --- | --- | --- | --- |
| always answer `list_tickets` (majority of the targets) | 0.360 (45/125) | — | — | 0.000 | `list_tickets` 125 |
| Qwen3-1.7B 4-bit, MLX, base | 0.168 (21/125) | 0.072 (9/125) | 0.272 (34/125) | 0.075 (6 of 80) | no call 34, `list_tickets` 33, `read_notes` 11 |
| Qwen3-1.7B 4-bit, MLX, LoRA SFT | 0.384 (48/125) | 0.272 (34/125) | 0.000 | 0.0375 (3 of 80) | `list_tickets` 110, `get_room` 12, `list_bills` 3 |

Source: `offline-mlx-base.json` and `offline-mlx-tuned.json` in this folder (per-example results, summary first),
written on the Mac by chain14 on 2026-11-30: tuned 03:40, base 03:57. The chain kept running after the cloud session
that started it stopped, so the base run was not missing, only unread. Both arms used the committed
`scripts/sft_offline_eval.py` and `scripts/mlx_serve.py` (same checksums), the same port and the same 125 examples in
the same order; the base server answered all of its requests with 200 during the run, so its "no call" rows are the
model's replies, not dropped requests.

Paired by example (tuned − base, tool name right): **+0.216** (bootstrap over examples, 95% +0.128 to +0.304; exact
McNemar 33 vs 6, p < 0.001). The gain is all on the majority tool. On the 45 steps whose target is `list_tickets`,
15 → 45 right. On the other 80 steps, 6 → 3 right: −0.0375 (95% −0.113 to +0.038; McNemar 3 vs 6, p = 0.51), no
gain and if anything a loss. The examples are steps of the same shifts, not independent, so these intervals are
narrower than they should be.

Ollama's Qwen3-8B and 1.7B were also run offline in chain14 (`~/.horizon-bench/sft/offline/ollama-*.json` on the
Mac). They are left out: 72% and 75% of their offline replies have no call, against 8% and 12% of replies in their
whole shifts, so the offline request path does not reproduce how the harness calls Ollama. That gap is not
explained yet.

## Reading

- **The loop closes, and the score does not move.** Export, training, serving and paired evaluation all ran on one
  Mac with no paid API. Tuned against base on the same server and seeds: 0 of 79 tickets completed under policy in
  both, no shift passed.
- **Tuning changed the format, not the decisions.** The tuned model calls a tool on every reply and never writes
  broken JSON, where the base left about three replies in four without a usable call. But 95% of its calls are
  `list_tickets`, the majority class of its targets (37%). It learned the most common answer, not to read a ticket
  and act on it: a majority-class collapse. The drop in held-out loss (0.869 to 0.193) fits this, since most of a
  target's tokens are the call template and the commonest tool.
- **Offline next-action accuracy says the same, at the step level.** On the 125 held-out steps the base model names
  the expert's tool 17% of the time and the tuned model 38%; always answering `list_tickets` would score 36%. The base is
  far below that constant and the tuned model barely above it. Tuning's whole gain is on the `list_tickets` steps (15 → 45 of 45); on the 80 steps where
  the expert did something else, the base names the right tool 6 times and the tuned model 3. The shift score and the
  step score agree: what was learned is the majority call, and the little the base could do on other steps was not
  kept.
- **Model sizes: the bench separates strong from weak, not weak from weaker.** DeepSeek completes about 0.85 of
  tickets; Qwen3-8B 6 of 80 (0.075); Qwen3-1.7B 3 of 79 under Ollama and none under MLX. DeepSeek − 8B is +0.80
  (95% +0.71 to +0.89); 8B − 1.7B is +0.04 with an interval that crosses zero (−0.04 to +0.10). All local models sit
  at the floor, so the shift score cannot rank them among themselves; a step-level measure such as the offline
  accuracy above is the kind that can, once it is run for every model.
- **The local 8B matches the hosted one.** Qwen3-8B under Ollama on this Mac completes 6 of 80; the same model on
  SiliconFlow's free tier, base arm of T20, completed 5 of 80 (`reports/t20-harness/results-sf.md`). Two serving
  stacks, one quantised, give the same floor, so the floor is the model, not the stack.
- **The tuned model is also below the untuned one on a working stack.** The same 1.7B under Ollama completes 3 of 79
  tickets; the tuned MLX model completes none. The paired comparison (same server) is the fair one for the tuning;
  the Ollama row shows that part of the MLX base's zero is the serving format, not the weights.
- **Why the tuning did not help (draft, in order of the evidence):** too little training (120 single-example steps,
  about 11% of one pass; a full pass is about 14 hours on the M4); a base model with little to sharpen (untuned, the 8B
  and the 1.7B each complete only a few tickets); and the data's prior (the expert polls the queue when idle, and the
  8k cut drops the long late-shift turns where decisions are made).
- **What would move it (not done here):** run the offline accuracy for the 8B on a request path that matches the shift
  runs, and use it as the gate before any whole-shift run (beat the constant `list_tickets` on the non-majority steps); down-sample
  `list_tickets` or weight targets by tool, and keep late turns; LoRA on Qwen3-8B on a GPU with a full epoch or more;
  then preference or RL training on the failed shifts (DPO on expert-vs-model steps, or RL with judge v2 as
  the reward, docs/zh/rl-env.md), since SFT on the expert alone never shows the model a penalty for polling.

## Files

- `scripts/export_sft.py`, `src/horizon_bench/sft_export.py`: the data.
- `scripts/sft_train_mlx.py`: the trainer (loss on the target turn only).
- `scripts/mlx_serve.py`: the server wrapper (cache cap; broken tool-call JSON passed on as a malformed call).
- `scripts/local_eval.sh`: export, train, serve, evaluate.
- `scripts/sft_results.py`: the tables above. `scripts/sft_offline_eval.py`: next-action accuracy.
- Per-example offline results: `offline-mlx-base.json`, `offline-mlx-tuned.json` (this folder).
- Runs: batches `local-rental-qwen3-8b`, `local-rental-qwen3-1-7b`, `local-rental-mlx-qwen3-1.7b-base`,
  `local-rental-mlx-qwen3-1.7b-sft` in the Mac's `runs/hb.sqlite`; the adapter is not committed (10 MB, in
  `~/.horizon-bench/sft/adapter` on the Mac).
