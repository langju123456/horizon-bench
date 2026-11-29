# KV cache of qwen3:8b: computed, then read from the inference server

Measured 2026-11-29 on the MacBook that ran every qwen3:8b experiment here (Ollama 0.32.1, Metal).

## Computed

`python scripts/kv_cache_calc.py --ollama qwen3:8b --ctx 4096 8192 16384 32768` reads the architecture from
`ollama show --verbose` and computes, per token, layers x KV heads x (key length + value length) x bytes per
element. qwen3:8b uses grouped-query attention (GQA): 32 query heads share 8 KV heads, so the cache stores 8.

layers 36, attention heads 32, KV heads 8, key/value length 128/128

| KV type | heads stored | bytes per token | 4096 tokens (MiB) | 8192 tokens (MiB) | 16384 tokens (MiB) | 32768 tokens (MiB) |
|---|---|---|---|---|---|---|
| f16 | GQA (as built): 8 | 147,456 | 576 | 1,152 | 2,304 | 4,608 |
| f16 | without GQA: 32 | 589,824 | 2,304 | 4,608 | 9,216 | 18,432 |
| q8_0 | GQA (as built): 8 | 78,336 | 306 | 612 | 1,224 | 2,448 |
| q8_0 | without GQA: 32 | 313,344 | 1,224 | 2,448 | 4,896 | 9,792 |
| q4_0 | GQA (as built): 8 | 41,472 | 162 | 324 | 648 | 1,296 |
| q4_0 | without GQA: 32 | 165,888 | 648 | 1,296 | 2,592 | 5,184 |

## Read from the server

Ollama starts `llama-server`, which logs the KV buffer it allocates. Two servers were asked to load the model:

| server | KV cache type | context | KV buffer in the log (MiB) | computed (MiB) |
|---|---|---|---|---|
| a second `ollama serve` started with defaults (`OLLAMA_DEBUG=1`, port 11435) | f16 | 4096 | 576.00 | 576 |
| same | f16 | 16384 | 2304.00 | 2,304 |
| the Mac's regular Ollama (launch agent sets `OLLAMA_KV_CACHE_TYPE=q8_0`, `OLLAMA_FLASH_ATTENTION=1`) | q8_0 | 8192 | 612.00 | 612 |
| same | q8_0 | 16384 | 1224.00 | 1,224 |
| same | q8_0 | 32768 | 2448.00 | 2,448 |

Every logged size equals the computed one. The log lines, verbatim (f16 server, then the regular server):

```
llama_kv_cache: size = 2304.00 MiB ( 16384 cells,  36 layers,  1/1 seqs), K (f16): 1152.00 MiB, V (f16): 1152.00 MiB
llama_kv_cache: size = 1224.00 MiB ( 16384 cells,  36 layers,  1/1 seqs), K (q8_0):  612.00 MiB, V (q8_0):  612.00 MiB
```

The weights take 4,977.62 MiB on the GPU plus 333.84 MiB mapped on the CPU (Q4_K_M), the same in every load. At the
16,384-token context the qwen3:8b runs used, the cache is 1,224 MiB with q8_0; it would be 2,304 MiB in f16 and
9,216 MiB in f16 without GQA, which is more than the weights.

## What `ollama ps` shows instead

The model's SIZE from `/api/ps` on the regular server, loaded at each context: 2048 tokens 5,482,699,816 bytes;
4096 5,645,229,096; 8192 6,079,350,046; 16384 6,620,404,776; 32768 7,570,582,404. From 16,384 to 32,768 tokens it
rises by 906 MiB while the logged KV buffer rises by 1,224 MiB: SIZE is Ollama's own estimate of the whole load
(weights, cache, compute buffers), not a reading of the KV cache, so the server log is the number to use.

## What this does not say

The numbers are the allocation for one sequence at the full context, made when the model loads; they say nothing
about how much of it a given conversation fills or about the provider-side caches measured in the rest of T1.
