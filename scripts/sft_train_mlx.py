"""LoRA SFT with MLX, loss on the target turn only (reports/sft-loop/README.md).

    ~/code/hb-sft-venv/bin/python scripts/sft_train_mlx.py --model ~/models/Qwen3-1.7B-mlx-4bit \
        --data ~/.horizon-bench/sft/data8k --adapter-path ~/.horizon-bench/sft/adapter --iters 400

Why not `mlx_lm lora --mask-prompt`: it computes logits for every position and masks afterwards. Our examples are
6-10k tokens of context (system prompt, 27 tool schemas, the shift so far) for a target of a few dozen tokens, and
the full logits (sequence x 152k vocabulary, in float32, plus their gradient) ran the M4 out of GPU memory at the
first training step. Here the backbone runs over the whole sequence, but the output head and the cross-entropy only
over the target span, which is what --mask-prompt learns anyway. LoRA layers, adapter file and adapter_config.json
are mlx_lm's own, so `mlx_lm.server --adapter-path` loads the result.

Runs on the Mac's Python 3.9 venv.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import time
from pathlib import Path

import mlx.core as mx
import mlx.nn as nn
import mlx.optimizers as optim
from mlx.utils import tree_flatten
from mlx_lm import load
from mlx_lm.tuner.trainer import grad_checkpoint
from mlx_lm.tuner.utils import linear_to_lora_layers


def encode(tok, row):
    """Token ids of the whole example and the index where the target (last assistant turn) starts."""
    full = tok.apply_chat_template(row["messages"], tools=row["tools"])
    prompt = tok.apply_chat_template(row["messages"][:-1], tools=row["tools"], add_generation_prompt=True)
    return full, len(prompt)


def peak() -> float:
    fn = getattr(mx, "get_peak_memory", None) or mx.metal.get_peak_memory
    return float(fn())


def head(model, h):
    if getattr(model, "lm_head", None) is not None:
        return model.lm_head(h)
    return model.model.embed_tokens.as_linear(h)  # tied embeddings (Qwen3 small models)


def loss_fn(model, tokens, start):
    h = model.model(tokens[None, :-1])  # hidden states after the final norm, predicting tokens[1:]
    logits = head(model, h[:, start - 1:, :]).astype(mx.float32)
    return nn.losses.cross_entropy(logits, tokens[None, start:]).mean()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", required=True)
    ap.add_argument("--data", required=True)
    ap.add_argument("--adapter-path", required=True)
    ap.add_argument("--iters", type=int, default=400)
    ap.add_argument("--num-layers", type=int, default=8)
    ap.add_argument("--rank", type=int, default=8)
    ap.add_argument("--scale", type=float, default=20.0)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--report", type=int, default=20)
    ap.add_argument("--val", type=int, default=20, help="valid examples scored before and after training")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    random.seed(args.seed)
    mx.random.seed(args.seed)
    model, tok = load(args.model)
    model.freeze()
    lora = {"rank": args.rank, "scale": args.scale, "dropout": 0.0}
    linear_to_lora_layers(model, args.num_layers, lora)
    grad_checkpoint(model.model.layers[0])
    trainable = sum(v.size for _, v in tree_flatten(model.trainable_parameters()))
    print(f"trainable parameters {trainable}", flush=True)

    data = Path(args.data)
    train = [encode(tok, json.loads(x)) for x in (data / "train.jsonl").read_text().splitlines()]
    valid = [encode(tok, json.loads(x)) for x in (data / "valid.jsonl").read_text().splitlines()][: args.val]

    def val_loss() -> float:
        return sum(loss_fn(model, mx.array(t), s).item() for t, s in valid) / max(1, len(valid))

    t0 = time.time()
    print(f"Iter 0: val loss {val_loss():.3f} ({len(valid)} examples)", flush=True)
    opt = optim.Adam(learning_rate=args.lr)
    step = nn.value_and_grad(model, loss_fn)
    order: list[int] = []
    run = 0.0
    for it in range(1, args.iters + 1):
        if not order:
            order = random.sample(range(len(train)), len(train))
        tokens, start = train[order.pop()]
        loss, grads = step(model, mx.array(tokens), start)
        opt.update(model, grads)
        mx.eval(model.parameters(), opt.state, loss)
        run += loss.item()
        if it % args.report == 0:
            print(f"Iter {it}: train loss {run / args.report:.3f}, {time.time() - t0:.0f} s, "
                  f"peak {peak() / 1e9:.1f} GB", flush=True)
            run = 0.0
        if not math.isfinite(loss.item()):
            raise SystemExit("loss is not finite")
    print(f"Iter {args.iters}: val loss {val_loss():.3f}", flush=True)
    out = Path(args.adapter_path)
    out.mkdir(parents=True, exist_ok=True)
    mx.save_safetensors(str(out / "adapters.safetensors"), dict(tree_flatten(model.trainable_parameters())))
    (out / "adapter_config.json").write_text(json.dumps(
        {"fine_tune_type": "lora", "num_layers": args.num_layers, "lora_parameters": lora, "model": args.model,
         "iters": args.iters, "learning_rate": args.lr, "loss": "target turn only"}, indent=2))
    print(f"saved {out}, {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    main()
