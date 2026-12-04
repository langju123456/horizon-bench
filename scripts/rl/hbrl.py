"""GPU side of reports/agentic-rl: token sequences, SFT (plain PyTorch), merge, vLLM evaluation and GRPO (TRL).

Run on Kaggle (GPU T4 x2) by scripts/rl/stage_main.py. Subcommands:
  selfcheck   token construction against TRL's own helpers, on a few expert shifts
  build-sft   expert shifts -> token ids + loss masks (jsonl)
  sft         LoRA SFT, loss only on kept assistant tokens, output head only at those positions
  merge       base + LoRA adapter -> one model folder (fp16 or bf16, HB_DTYPE)
  eval        greedy multi-turn rollouts with vLLM, the same loop TRL runs during GRPO
  offline     next-action accuracy on held-out expert steps
  grpo        TRL GRPOTrainer(environment_factory=RentalShift); vLLM server must already be running

The conversation is built exactly as TRL 1.19 builds it during GRPO: the prompt rendered with the generation prompt,
each assistant turn as the model's own tokens, each batch of tool results as the suffix `_get_tool_suffix_ids` makes.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

from horizon_bench.trl_env import RentalShift, eval_seed, expert_episode, prompt_messages

CHAT_KW = {"enable_thinking": False}
TOOLS = RentalShift.TOOL_SCHEMAS
TOOL_NAMES = {t["function"]["name"] for t in TOOLS}
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
# fp16 on a T4 (no bf16 there); bf16 on Ampere or newer (RTX 4090, A100), which needs no loss scaling
DTYPE = os.environ.get("HB_DTYPE", "fp16")
if DTYPE not in ("fp16", "bf16"):
    raise SystemExit("HB_DTYPE must be fp16 or bf16")


def torch_dtype() -> Any:
    import torch

    return torch.bfloat16 if DTYPE == "bf16" else torch.float16


def attention_without_gqa_kernel() -> None:
    """Keep training attention memory linear in sequence length on a T4.

    With no attention mask, transformers asks SDPA for grouped-query attention (`enable_gqa=True`). On a T4 (no
    FlashAttention, sm75) that request falls back to the math kernel, which materialises the full attention matrix:
    16 heads x 6k x 6k in fp32 is about 2.2 GiB per layer, and the smoke run's SFT step ran out of memory there.
    Repeating the key/value heads instead lets SDPA pick the memory-efficient kernel."""
    import transformers.integrations.sdpa_attention as sdpa

    sdpa.use_gqa_in_sdpa = lambda *args, **kwargs: False


# ---- tokens --------------------------------------------------------------------------------------------------
def load_tokenizer(path: str) -> tuple[Any, str | None]:
    from transformers import AutoTokenizer
    from trl.chat_template_utils import (
        add_response_schema,
        get_training_chat_template,
        is_chat_template_prefix_preserving,
    )

    tok = AutoTokenizer.from_pretrained(path)
    if getattr(tok, "response_template", None) is None and getattr(tok, "response_schema", None) is None:
        tok = add_response_schema(tok)
    tmpl = None if is_chat_template_prefix_preserving(tok) else get_training_chat_template(tok)
    return tok, tmpl


def eos_ids(tok: Any) -> set[int]:
    ids = {tok.eos_token_id, tok.convert_tokens_to_ids("<|im_end|>"), tok.convert_tokens_to_ids("<|endoftext|>")}
    return {i for i in ids if isinstance(i, int) and i >= 0}


def render(tok: Any, tmpl: str | None, messages: list[dict[str, Any]], tools: Any = None,
           gen: bool = False) -> list[int]:
    out = tok.apply_chat_template(messages, tools=tools, chat_template=tmpl, add_generation_prompt=gen, tokenize=True,
                                  return_dict=False, **CHAT_KW)
    return list(out["input_ids"] if isinstance(out, dict) else out)


def prompt_ids(tok: Any, tmpl: str | None) -> list[int]:
    return render(tok, tmpl, prompt_messages(), tools=TOOLS, gen=True)


def tool_suffix_ids(tok: Any, tmpl: str | None, tool_messages: list[dict[str, Any]]) -> list[int]:
    """TRL 1.19 `GRPOTrainer._get_tool_suffix_ids`, line for line."""
    dummy = [{"role": "user", "content": "dummy"},
             {"role": "assistant", "content": "",
              "tool_calls": [{"type": "function", "function": {"name": tool_messages[0]["name"], "arguments": {}}}]}]
    prefix = render(tok, tmpl, dummy, gen=False)
    full = render(tok, tmpl, dummy + tool_messages, gen=True)
    while not tok.decode(prefix[-1:]).strip():
        prefix = prefix[:-1]
    if full[: len(prefix)] != prefix:
        raise ValueError("Unexpected tokenization: the trimmed prefix IDs are not a prefix of the full IDs.")
    suffix = full[len(prefix):]
    if suffix and suffix[0] in eos_ids(tok):
        suffix = suffix[1:]
    return suffix


def assistant_ids(tok: Any, tmpl: str | None, message: dict[str, Any]) -> list[int]:
    """The tokens the model emits for `message` after the generation prompt, ending with <|im_end|>."""
    dummy = [{"role": "user", "content": "dummy"}]
    head = render(tok, tmpl, dummy, gen=True)
    full = render(tok, tmpl, [*dummy, message], gen=False)
    if full[: len(head)] != head:
        raise ValueError("assistant turn does not start with the generation prompt: "
                         f"{tok.decode(head[-12:])!r} vs {tok.decode(full[len(head) - 12: len(head) + 4])!r}")
    out = full[len(head):]
    while out and not tok.decode(out[-1:]).strip():
        out = out[:-1]
    if not out or out[-1] not in eos_ids(tok):
        raise ValueError(f"assistant turn does not end with an end-of-turn token: {tok.decode(out[-6:])!r}")
    return out


def episode_tokens(tok: Any, tmpl: str | None, ep: dict[str, Any], rng: random.Random,
                   keep_list: float) -> dict[str, Any]:
    ids = prompt_ids(tok, tmpl)
    mask = [0] * len(ids)
    turns, i, kept, targets = ep["turns"], 0, Counter(), Counter()
    while i < len(turns):
        msg = turns[i]
        assert msg["role"] == "assistant", msg
        name = msg["tool_calls"][0]["function"]["name"] if msg.get("tool_calls") else "(text)"
        # the shift's first list_tickets is always a target; later ones (polling) with probability keep_list
        keep = name != "list_tickets" or targets["list_tickets"] == 0 or rng.random() < keep_list
        a = assistant_ids(tok, tmpl, msg)
        ids += a
        mask += [1 if keep else 0] * len(a)
        targets[name] += 1
        kept[name] += keep
        i += 1
        results = []
        while i < len(turns) and turns[i]["role"] == "tool":
            results.append(turns[i])
            i += 1
        if results:
            s = tool_suffix_ids(tok, tmpl, results)
            ids += s
            mask += [0] * len(s)
    return {"seed": ep["seed"], "ids": ids, "mask": mask, "kept": dict(kept), "targets": dict(targets),
            "prompt_len": len(prompt_ids(tok, tmpl))}


# ---- selfcheck and data ----------------------------------------------------------------------------------------
def cmd_selfcheck(a: argparse.Namespace) -> None:
    from trl.chat_template_utils import parse_response

    tok, tmpl = load_tokenizer(a.model)
    out: dict[str, Any] = {"training_template_swapped": tmpl is not None}
    p = prompt_ids(tok, tmpl)
    out["prompt_tokens"] = len(p)
    out["prompt_tail"] = tok.decode(p[-24:])
    lens, comp = [], []
    for seed in range(a.n):
        ep = expert_episode(seed)
        t = episode_tokens(tok, tmpl, ep, random.Random(0), 1.0)
        lens.append(len(t["ids"]))
        comp.append(len(t["ids"]) - t["prompt_len"])
        # each assistant turn parses back to the expert's call, as TRL would parse the model's reply
        n_ok, n = 0, 0
        for msg in ep["turns"]:
            if msg["role"] != "assistant":
                continue
            ids = assistant_ids(tok, tmpl, msg)
            parsed = parse_response(tok, ids, prefix=p, tools=TOOLS)
            if msg.get("tool_calls"):
                n += 1
                want = msg["tool_calls"][0]["function"]
                got = (parsed.get("tool_calls") or [{}])[0].get("function", {})
                n_ok += got.get("name") == want["name"] and got.get("arguments") == want["arguments"]
        out.setdefault("parse_roundtrip", []).append(f"{n_ok}/{n}")
        if seed == 0:
            out["first_assistant_turn"] = tok.decode(assistant_ids(tok, tmpl, ep["turns"][0]))
            first_tool = [m for m in ep["turns"][1:2]]
            out["first_tool_suffix"] = tok.decode(tool_suffix_ids(tok, tmpl, first_tool))[:600]
            whole = render(tok, tmpl, ep["prompt"] + ep["turns"], tools=TOOLS, gen=False)
            same = 0
            while same < min(len(whole), len(t["ids"])) and whole[same] == t["ids"][same]:
                same += 1
            diff = tok.decode(t["ids"][same: same + 12]) if same < len(t["ids"]) else ""
            out["concat_vs_whole_render"] = {"concat": len(t["ids"]), "whole": len(whole), "same_prefix": same,
                                             "first_diff": diff}
    out["episode_tokens"] = {"min": min(lens), "max": max(lens), "mean": sum(lens) / len(lens)}
    out["completion_tokens"] = {"min": min(comp), "max": max(comp), "mean": sum(comp) / len(comp)}
    print(json.dumps(out, ensure_ascii=False, indent=1))
    Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=1))


def cmd_build_sft(a: argparse.Namespace) -> None:
    tok, tmpl = load_tokenizer(a.model)
    rng = random.Random(a.seed)
    kept, targets, n_tok = Counter(), Counter(), []
    with open(a.out, "w") as fh:
        for seed in range(a.first, a.first + a.n):
            ep = expert_episode(seed)
            assert ep["summary"]["success"], seed
            t = episode_tokens(tok, tmpl, ep, rng, a.keep_list)
            kept.update(t["kept"])
            targets.update(t["targets"])
            n_tok.append(len(t["ids"]))
            fh.write(json.dumps(t) + "\n")
    stats = {"episodes": a.n, "tokens_max": max(n_tok), "tokens_mean": sum(n_tok) / len(n_tok),
             "targets": dict(targets), "kept": dict(kept),
             "list_tickets_share_of_kept": kept["list_tickets"] / max(1, sum(kept.values()))}
    print(json.dumps(stats))
    Path(a.out + ".stats.json").write_text(json.dumps(stats, indent=1))


# ---- SFT -----------------------------------------------------------------------------------------------------
def cmd_sft(a: argparse.Namespace) -> None:
    import torch
    import torch.nn.functional as F
    from peft import LoraConfig, get_peft_model
    from transformers import AutoModelForCausalLM

    attention_without_gqa_kernel()
    torch.manual_seed(a.seed)
    with open(a.data) as fh:
        rows = [json.loads(line) for line in fh]
    model = AutoModelForCausalLM.from_pretrained(a.model, dtype=torch_dtype()).cuda()
    model.config.use_cache = False
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    model.enable_input_require_grads()
    model = get_peft_model(model, LoraConfig(r=a.rank, lora_alpha=2 * a.rank, lora_dropout=0.0,
                                             target_modules="all-linear", task_type="CAUSAL_LM"))
    trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
    params = [p for p in model.parameters() if p.requires_grad]
    opt = torch.optim.AdamW(params, lr=a.lr, weight_decay=0.0)
    total = math.ceil(a.epochs * len(rows) / a.accum) if a.max_steps <= 0 else a.max_steps
    warm = max(1, int(0.03 * total))
    sched = torch.optim.lr_scheduler.LambdaLR(
        opt, lambda s: min(1.0, (s + 1) / warm) * 0.5 * (1 + math.cos(math.pi * min(1.0, s / total))))
    scaler = torch.amp.GradScaler("cuda", enabled=DTYPE == "fp16")
    inner = model.base_model.model  # Qwen3ForCausalLM with LoRA layers inside
    log, step, micro, t0 = [], 0, 0, time.time()
    rng = random.Random(a.seed)
    model.train()
    for _epoch in range(math.ceil(a.epochs)):
        order = list(range(len(rows)))
        rng.shuffle(order)
        for j in order:
            row = rows[j]
            ids = torch.tensor(row["ids"], device="cuda")[None]
            mask = torch.tensor(row["mask"], device="cuda")
            pos = (mask[1:] == 1).nonzero().squeeze(-1)  # hidden state at t predicts token t+1
            with torch.autocast("cuda", dtype=torch_dtype()):
                hidden = inner.model(input_ids=ids).last_hidden_state[0]
                logits = inner.lm_head(hidden[pos]).float()
            loss = F.cross_entropy(logits, ids[0, pos + 1])
            scaler.scale(loss / a.accum).backward()
            micro += 1
            if micro % a.accum == 0:
                scaler.unscale_(opt)
                gn = torch.nn.utils.clip_grad_norm_(params, 1.0)
                scaler.step(opt)
                scaler.update()
                opt.zero_grad(set_to_none=True)
                sched.step()
                step += 1
                log.append({"step": step, "loss": float(loss), "grad_norm": float(gn), "lr": sched.get_last_lr()[0],
                            "s": round(time.time() - t0, 1),
                            "mem_gb": round(torch.cuda.max_memory_allocated() / 2**30, 2)})
                if step % 5 == 0 or step == 1:
                    print(json.dumps(log[-1]), flush=True)
                if step >= total:
                    break
        if step >= total:
            break
    Path(a.out).mkdir(parents=True, exist_ok=True)
    model.save_pretrained(a.out)
    summary = {"steps": step, "examples_seen": micro, "trainable_params": trainable,
               "wall_s": round(time.time() - t0, 1),
               "peak_mem_gb": round(torch.cuda.max_memory_allocated() / 2**30, 2), "log": log}
    Path(a.out, "train_log.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps({k: v for k, v in summary.items() if k != "log"}))


def cmd_merge(a: argparse.Namespace) -> None:
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    base = AutoModelForCausalLM.from_pretrained(a.model, dtype=torch_dtype())
    merged = PeftModel.from_pretrained(base, a.adapter).merge_and_unload()
    merged.save_pretrained(a.out)
    AutoTokenizer.from_pretrained(a.model).save_pretrained(a.out)
    print(json.dumps({"merged": a.out}))


# ---- rollouts with vLLM ------------------------------------------------------------------------------------------
class Episode:
    def __init__(self, seed: int, ids: list[int]) -> None:
        self.seed, self.env = seed, RentalShift()
        self.env.reset(seed=seed)
        self.ids, self.prompt_len, self.used = list(ids), len(ids), 0
        self.done, self.end, self.malformed, self.texts = False, "", 0, []
        self.turn_call_counts: list[int] = []


def call_tools(env: RentalShift, calls: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """TRL's tool loop: run each call, an exception becomes {"error": ...}, the result is str()'d."""
    out = []
    for call in calls:
        fn = call.get("function", {})
        name, args = fn.get("name", "unknown"), fn.get("arguments") or {}
        try:
            if name not in TOOL_NAMES:
                raise ValueError(f"Tool {name} not found.")
            if isinstance(args, str):
                args = json.loads(args)
            result: Any = getattr(env, name)(**args)
        except Exception as e:
            result = {"error": str(e)}
        out.append({"role": "tool", "name": name, "content": result if isinstance(result, list) else str(result)})
    return out


def rollouts(llm: Any, tok: Any, tmpl: str | None, seeds: list[int], max_completion: int,
             temperature: float = 0.0) -> list[dict[str, Any]]:
    from trl.chat_template_utils import parse_response
    from vllm import SamplingParams

    p = prompt_ids(tok, tmpl)
    eps = [Episode(s, p) for s in seeds]
    stop = sorted(eos_ids(tok))
    while True:
        live = [e for e in eps if not e.done]
        if not live:
            break
        params = [SamplingParams(temperature=temperature, max_tokens=max(1, max_completion - e.used),
                                 stop_token_ids=stop, seed=0) for e in live]
        outs = llm.generate([{"prompt_token_ids": e.ids} for e in live], params, use_tqdm=False)
        for e, o in zip(live, outs, strict=True):
            gen = list(o.outputs[0].token_ids)
            if o.outputs[0].finish_reason == "stop" and (not gen or gen[-1] not in stop):
                gen.append(tok.convert_tokens_to_ids("<|im_end|>"))
            before = list(e.ids)
            e.ids += gen
            e.used += len(gen)
            parsed = parse_response(tok, gen, prefix=before, tools=TOOLS)
            calls = parsed.get("tool_calls") or []
            e.turn_call_counts.append(len(calls))
            text = tok.decode(gen)
            if not calls:
                e.malformed += "<tool_call>" in text
                e.texts.append(text[:300])
                e.done, e.end = True, ("out_of_tokens" if o.outputs[0].finish_reason == "length" else "no_call")
                continue
            results = call_tools(e.env, calls)
            suffix = tool_suffix_ids(tok, tmpl, results)
            if e.used + len(suffix) > max_completion:
                e.done, e.end = True, "out_of_tokens"
                continue
            e.ids += suffix
            e.used += len(suffix)
            if e.used == max_completion:
                e.done, e.end = True, "out_of_tokens"
    rows = []
    for e in eps:
        e.env.get_reward()
        s = dict(e.env.summary or {})
        s.update({"end": e.end, "malformed": e.malformed, "completion_tokens": e.used, "last_text": e.texts[-1:]})
        s.update(turn_call_counts=e.turn_call_counts, per_ticket=e.env.verdict["metrics"]["per_ticket"],
                 actions=[{k: r.get(k) for k in ("step", "tool", "args", "flags")} for r in e.env.env.records
                          if r.get("tool")])
        rows.append(s)
    return rows


def summarise(rows: list[dict[str, Any]]) -> dict[str, Any]:
    tools = Counter()
    for r in rows:
        tools.update(r["tools"])
    n_calls = sum(tools.values())
    tickets = sum(r["tickets"] or 0 for r in rows)
    return {"episodes": len(rows), "cup_share": sum(r["tickets_cup"] or 0 for r in rows) / max(1, tickets),
            "tickets": tickets, "tickets_cup": sum(r["tickets_cup"] or 0 for r in rows),
            "success": sum(r["success"] for r in rows), "reward_mean": sum(r["reward"] for r in rows) / len(rows),
            "calls": n_calls, "tool_share": {k: round(v / max(1, n_calls), 3) for k, v in tools.most_common()},
            "collapse": any(v / max(1, n_calls) > 0.6 for v in tools.values()),
            "ended": dict(Counter(r["ended_by"] for r in rows)), "loop_end": dict(Counter(r["end"] for r in rows)),
            "malformed": sum(r["malformed"] for r in rows),
            "completion_tokens_mean": sum(r["completion_tokens"] for r in rows) / len(rows)}


def make_llm(model: str, max_model_len: int, mem: float) -> Any:
    from vllm import LLM

    return LLM(model=model, dtype="bfloat16" if DTYPE == "bf16" else "half", max_model_len=max_model_len,
               gpu_memory_utilization=mem,
               enable_prefix_caching=True, seed=0)


def cmd_eval(a: argparse.Namespace) -> None:
    tok, tmpl = load_tokenizer(a.model)
    llm = make_llm(a.model, a.max_model_len, a.mem)
    t0 = time.time()
    indices = range(a.first, a.first + a.n)
    seeds = list(indices) if a.dev else [eval_seed(i) for i in indices]
    rows = []
    batch = a.batch_size or len(seeds)
    for offset in range(0, len(seeds), batch):
        chunk = rollouts(llm, tok, tmpl, seeds[offset:offset + batch], a.max_completion)
        rows.extend(chunk)
        if a.batch_size:
            print(f"{a.arm}: scored {len(rows)}/{len(seeds)} seeds", flush=True)
    out = {"arm": a.arm, "model": a.model, "seeds": [a.first, a.first + a.n], "wall_s": round(time.time() - t0, 1),
           "summary": summarise(rows), "episodes": rows}
    Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(json.dumps({"arm": a.arm, **out["summary"], "wall_s": out["wall_s"]}, ensure_ascii=False))


def cmd_offline(a: argparse.Namespace) -> None:
    from trl.chat_template_utils import parse_response
    from vllm import SamplingParams

    tok, tmpl = load_tokenizer(a.model)
    llm = make_llm(a.model, a.max_model_len, a.mem)
    stop = sorted(eos_ids(tok))
    items = []
    for seed in range(a.first, a.first + a.n):
        ep = expert_episode(seed)
        ids = prompt_ids(tok, tmpl)
        turns, i = ep["turns"], 0
        while i < len(turns):
            msg = turns[i]
            if msg.get("tool_calls"):
                items.append({"seed": seed, "ids": list(ids), "want": msg["tool_calls"][0]["function"]})
            ids += assistant_ids(tok, tmpl, msg)
            i += 1
            res = []
            while i < len(turns) and turns[i]["role"] == "tool":
                res.append(turns[i])
                i += 1
            if res:
                ids += tool_suffix_ids(tok, tmpl, res)
    sp = SamplingParams(temperature=0.0, max_tokens=256, stop_token_ids=stop, seed=0)
    outs = llm.generate([{"prompt_token_ids": it["ids"]} for it in items], sp, use_tqdm=False)
    cells: dict[str, Counter] = {"list_tickets": Counter(), "other": Counter()}
    predicted = Counter()
    predictions = []
    for it, o in zip(items, outs, strict=True):
        gen = list(o.outputs[0].token_ids)
        parsed = parse_response(tok, gen, prefix=it["ids"], tools=TOOLS)
        got = (parsed.get("tool_calls") or [{}])[0].get("function", {})
        predictions.append({"seed": it["seed"], "want": it["want"], "got": got})
        cell = cells["list_tickets" if it["want"]["name"] == "list_tickets" else "other"]
        cell["n"] += 1
        cell["name"] += got.get("name") == it["want"]["name"]
        cell["name_args"] += got.get("name") == it["want"]["name"] and got.get("arguments") == it["want"]["arguments"]
        cell["no_call"] += not got
        predicted[got.get("name", "(no call)")] += 1
    out = {"arm": a.arm, "items": len(items),
           "cells": {k: {**v, "name_acc": v["name"] / max(1, v["n"]), "name_args_acc": v["name_args"] / max(1, v["n"])}
                     for k, v in cells.items()},
           "predicted": dict(predicted.most_common(10))}
    Path(a.out).write_text(json.dumps({**out, "predictions": predictions}, ensure_ascii=False, indent=1))
    print(json.dumps(out))


# ---- GRPO ------------------------------------------------------------------------------------------------------
def cmd_grpo(a: argparse.Namespace) -> None:
    import torch
    from datasets import Dataset
    from peft import LoraConfig
    from transformers import TrainerCallback
    from trl import GRPOConfig, GRPOTrainer

    attention_without_gqa_kernel()

    class HBGRPOTrainer(GRPOTrainer):
        """Render the toolbox's own JSON schemas instead of schemas derived from the methods' type hints, and keep
        the compute ledger: wall time of each rollout batch (generation + tool calls + reward) against the rest of the
        optimizer step (forward, backward, weight sync)."""

        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(*args, **kwargs)
            self._env_tools = {name: list(TOOLS) for name in self._env_tools}
            self.ledger: list[dict[str, float]] = []
            self._t_step = time.time()

        def _generate_and_score_completions(self, inputs: Any) -> Any:
            t0 = time.time()
            out = super()._generate_and_score_completions(inputs)
            self.ledger.append({"step": self.state.global_step, "rollout_s": time.time() - t0, "at": time.time()})
            return out

    prompt = prompt_messages()
    ds = Dataset.from_list([{"prompt": prompt, "seed": s} for s in range(a.first, a.first + a.n)])
    cfg = GRPOConfig(
        output_dir=a.out, learning_rate=a.lr, per_device_train_batch_size=1, gradient_accumulation_steps=a.accum,
        num_generations=a.group, max_completion_length=a.max_completion, max_steps=a.steps, temperature=1.0,
        beta=0.0, use_vllm=True, vllm_mode="server", vllm_server_base_url=a.vllm_url,
        chat_template_kwargs=CHAT_KW, fp16=DTYPE == "fp16", bf16=DTYPE == "bf16", gradient_checkpointing=True,
        model_init_kwargs={"dtype": "bfloat16" if DTYPE == "bf16" else "float16"}, logging_steps=1,
        save_strategy="steps", save_steps=a.save_every, report_to="none", seed=0, log_completions=False)
    peft_cfg = LoraConfig(r=a.rank, lora_alpha=2 * a.rank, lora_dropout=0.0, target_modules="all-linear",
                          task_type="CAUSAL_LM")
    class SaveBoundary(TrainerCallback):
        def on_step_end(self, args: Any, state: Any, control: Any, **kwargs: Any) -> Any:
            if a.stop_at and state.global_step >= a.stop_at:
                control.should_save = control.should_training_stop = True
            return control

    trainer = HBGRPOTrainer(model=a.model, args=cfg, train_dataset=ds, environment_factory=RentalShift,
                            peft_config=peft_cfg, callbacks=[SaveBoundary()])
    t0 = time.time()
    start_step = 0
    if a.resume:
        start_step = json.loads(Path(a.resume, "trainer_state.json").read_text())["global_step"]
    if not start_step < (a.stop_at or a.steps) <= a.steps:
        raise ValueError("expected start_step < stop_at <= total steps")
    trainer.train(resume_from_checkpoint=a.resume)
    if trainer.state.global_step != (a.stop_at or a.steps):
        raise RuntimeError(f"unexpected final step: {trainer.state.global_step}")
    trainer.save_model(a.out)
    wall = time.time() - t0
    Path(a.out, "log_history.json").write_text(json.dumps(trainer.state.log_history, indent=1))
    rollout = sum(x["rollout_s"] for x in trainer.ledger)
    logs = [h for h in trainer.state.log_history if "frac_reward_zero_std" in h]
    zero = [h["frac_reward_zero_std"] for h in logs]
    ledger = {"start_step": start_step, "steps": trainer.state.global_step, "wall_s": round(wall, 1),
              "uses_grad_scaler": trainer.accelerator.scaler is not None,
              "rollout_s": round(rollout, 1),
              "train_and_sync_s": round(wall - rollout, 1), "rollout_share": round(rollout / max(wall, 1e-9), 3),
              "s_per_step": round(wall / (trainer.state.global_step - start_step), 1),
              "frac_reward_zero_std_mean": round(sum(zero) / len(zero), 3) if zero else None,
              "peak_mem_gb": round(torch.cuda.max_memory_allocated() / 2**30, 2), "dtype": DTYPE,
              "batches": trainer.ledger}
    Path(a.out, "ledger.json").write_text(json.dumps(ledger, indent=1))
    print(json.dumps({k: v for k, v in ledger.items() if k != "batches"}))


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("selfcheck")
    s.add_argument("--model", default="Qwen/Qwen3-1.7B")
    s.add_argument("--n", type=int, default=3)
    s.add_argument("--out", default="selfcheck.json")
    s = sub.add_parser("build-sft")
    s.add_argument("--model", default="Qwen/Qwen3-1.7B")
    s.add_argument("--first", type=int, default=0)
    s.add_argument("--n", type=int, default=200)
    s.add_argument("--keep-list", type=float, default=1 / 3)
    s.add_argument("--seed", type=int, default=0)
    s.add_argument("--out", required=True)
    s = sub.add_parser("sft")
    s.add_argument("--model", default="Qwen/Qwen3-1.7B")
    s.add_argument("--data", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--epochs", type=float, default=2.0)
    s.add_argument("--max-steps", type=int, default=0)
    s.add_argument("--accum", type=int, default=4)
    s.add_argument("--lr", type=float, default=1e-4)
    s.add_argument("--rank", type=int, default=16)
    s.add_argument("--seed", type=int, default=0)
    s = sub.add_parser("merge")
    s.add_argument("--model", default="Qwen/Qwen3-1.7B")
    s.add_argument("--adapter", required=True)
    s.add_argument("--out", required=True)
    for name in ("eval", "offline"):
        s = sub.add_parser(name)
        s.add_argument("--model", required=True)
        if name == "eval":
            s.add_argument("--dev", action="store_true")
            s.add_argument("--batch-size", type=int, default=0)
        s.add_argument("--arm", required=True)
        s.add_argument("--first", type=int, default=0 if name == "eval" else 1000)
        s.add_argument("--n", type=int, default=40 if name == "eval" else 30)
        s.add_argument("--max-completion", type=int, default=4096)
        s.add_argument("--max-model-len", type=int, default=8192)
        s.add_argument("--mem", type=float, default=0.85)
        s.add_argument("--out", required=True)
    s = sub.add_parser("grpo")
    s.add_argument("--model", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--first", type=int, default=2000)
    s.add_argument("--n", type=int, default=400)
    s.add_argument("--steps", type=int, default=100)
    s.add_argument("--group", type=int, default=8)
    s.add_argument("--accum", type=int, default=16)
    s.add_argument("--lr", type=float, default=1e-5)
    s.add_argument("--rank", type=int, default=16)
    s.add_argument("--max-completion", type=int, default=4096)
    s.add_argument("--save-every", type=int, default=25)
    s.add_argument("--stop-at", type=int)
    s.add_argument("--resume")
    s.add_argument("--vllm-url", default="http://127.0.0.1:8000")
    a = ap.parse_args(argv)
    {"selfcheck": cmd_selfcheck, "build-sft": cmd_build_sft, "sft": cmd_sft, "merge": cmd_merge, "eval": cmd_eval,
     "offline": cmd_offline, "grpo": cmd_grpo}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
