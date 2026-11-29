"""KV cache size of a model, from its own architecture numbers (T1, part C).

    python scripts/kv_cache_calc.py --ollama qwen3:8b --ctx 4096 16384 32768
    python scripts/kv_cache_calc.py --config config.json --ctx 16384        # a Hugging Face config.json

Per token, every layer stores one key and one value vector per KV head:
    bytes per token = layers x kv_heads x (key_length + value_length) x bytes per element
which is the usual 2 x layers x kv_heads x head_dim x bytes when key and value have the same length. With grouped-
query attention (GQA) several query heads share one KV head; "without GQA" below sets kv_heads = attention heads.
Bytes per element: f16 2; q8_0 and q4_0 store blocks of 32 values with one f16 scale (34 and 18 bytes per block).
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path

BYTES = {"f16": 2.0, "q8_0": 34 / 32, "q4_0": 18 / 32}


def from_ollama(model: str) -> dict[str, int]:
    text = subprocess.run(["ollama", "show", model, "--verbose"], capture_output=True, text=True, check=True).stdout
    return parse_ollama(text)


def parse_ollama(text: str) -> dict[str, int]:
    def val(key: str) -> int:
        m = re.search(rf"\.{re.escape(key)}\s+(\d+)", text)
        if not m:
            raise SystemExit(f"{key} not found in ollama show output")
        return int(m.group(1))

    return {"layers": val("block_count"), "heads": val("attention.head_count"),
            "kv_heads": val("attention.head_count_kv"), "key_length": val("attention.key_length"),
            "value_length": val("attention.value_length")}


def from_config(path: Path) -> dict[str, int]:
    c = json.loads(path.read_text())
    head_dim = c.get("head_dim") or c["hidden_size"] // c["num_attention_heads"]
    return {"layers": c["num_hidden_layers"], "heads": c["num_attention_heads"],
            "kv_heads": c.get("num_key_value_heads", c["num_attention_heads"]), "key_length": head_dim,
            "value_length": head_dim}


def per_token(a: dict[str, int], dtype: str, kv_heads: int | None = None) -> float:
    return a["layers"] * (kv_heads or a["kv_heads"]) * (a["key_length"] + a["value_length"]) * BYTES[dtype]


def table(a: dict[str, int], ctxs: list[int]) -> str:
    lines = [f"layers {a['layers']}, attention heads {a['heads']}, KV heads {a['kv_heads']}, "
             f"key/value length {a['key_length']}/{a['value_length']}", "",
             "| KV type | heads stored | bytes per token | " + " | ".join(f"{c} tokens (MiB)" for c in ctxs) + " |",
             "|---|---|---|" + "---|" * len(ctxs)]
    for dtype in BYTES:
        for label, kv in (("GQA (as built)", a["kv_heads"]), ("without GQA", a["heads"])):
            b = per_token(a, dtype, kv)
            lines.append(f"| {dtype} | {label}: {kv} | {b:,.0f} | "
                         + " | ".join(f"{b * c / 2**20:,.0f}" for c in ctxs) + " |")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--ollama", help="model name for `ollama show --verbose`")
    src.add_argument("--ollama-show-file", type=Path, help="saved output of `ollama show --verbose`")
    src.add_argument("--config", type=Path, help="a Hugging Face config.json")
    ap.add_argument("--ctx", type=int, nargs="+", default=[4096, 16384, 32768])
    args = ap.parse_args()
    if args.ollama:
        arch = from_ollama(args.ollama)
    elif args.ollama_show_file:
        arch = parse_ollama(args.ollama_show_file.read_text())
    else:
        arch = from_config(args.config)
    print(table(arch, args.ctx))


if __name__ == "__main__":
    main()
