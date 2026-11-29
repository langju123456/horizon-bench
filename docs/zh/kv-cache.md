# KV cache 与前缀缓存：推理一侧怎么复用，harness 一侧怎么不浪费

## 1. 它解决什么问题，它是什么

**KV cache（键值缓存）**：Transformer 生成每个新 token 时，要和之前所有 token 的键（key）、值（value）向量做注意力计算；把这些向量存下来，后面的 token 直接复用，不必每生成一个 token 都把整段输入重算一遍。**前缀缓存（prefix cache / context caching）**：再往前一步，服务端把「请求开头那一段」的 KV 存下来，下一个请求开头完全相同时直接取用，这一段按命中价计费（DeepSeek Flash 命中价约为未命中的 1/50）。它解决的问题是：agent 每一步都把整个对话重新发一遍，开头的 system prompt、工具定义和旧消息每步都一样，不复用就每步都重新付这部分的计算和钱。

出处：Manus《Context Engineering for AI Agents》第一节 Design Around the KV-Cache（前缀稳定、只追加、确定性序列化）和第二节 Mask, Don't Remove（循环中途不增删工具）[原文](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus)；DeepSeek API 文档 Context Caching（默认开启，前缀完全一致才命中，尽力而为，用量字段 `prompt_cache_hit_tokens`）；vLLM 文档 Automatic Prefix Caching（每个 KV 块的哈希由父块哈希和本块 token 组成，只缓存满块，按块 LRU 淘汰）；Anthropic 文档 Prompt caching（按 tools → system → messages 的顺序覆盖前缀）。

## 2. 结构

推理一侧：

```mermaid
flowchart LR
  subgraph prefill[prefill：一次算完整段输入]
    T1[token 1..n] --> KV[(每层每个 KV 头的 K、V 向量\n存进 KV cache)]
  end
  subgraph decode[decode：一次生成一个 token]
    N[新 token] -- 只算它自己的 Q、K、V --> A[注意力：新 Q 对 KV cache 里全部 K、V]
    A --> N2[下一个 token]
  end
  KV --> A
  subgraph pc[前缀缓存：跨请求]
    B1[块 1 哈希 = h(token 1..16)] --> B2[块 2 哈希 = h(块1哈希, token 17..32)] --> B3[...]
  end
  pc -. 新请求开头的块哈希相同 = 命中, 跳过这些块的 prefill .-> prefill
```

harness 一侧（本仓库 `agents/llm.py`）：

```mermaid
flowchart LR
  R["一次请求 = system（self.system）+ tools（self.tools）+ messages（st.messages）"]
  S[start_session：清空成 system + 开场消息\n→ 之后的旧消息全部失效] --> R
  T[_trim / micro / summary：改写第 2 条或某条 tool 消息\n→ 改写点之后失效] --> R
  P[cache probe：ts-prefix 改 system 开头 → 全部失效\nts-suffix 改最后一条 → 只丢最后一段\ntool-shuffle 改工具顺序 → system 之后全部失效] --> R
  R --> C[_call_model：记录 cached_tokens / prompt_tokens]
```

## 3. 用本仓库的数据走一遍

qwen3:8b：36 层，32 个查询头共用 8 个 KV 头（GQA，grouped-query attention），每个头的 key 和 value 各 128 维。每个 token 要存 36 × 8 × (128 + 128) 个数，f16 每个 2 字节，就是 147,456 字节。16,384 个 token 是 2,304 MiB；这台 Mac 上的 Ollama 设了 `OLLAMA_KV_CACHE_TYPE=q8_0`（每 32 个数 34 字节），所以是 1,224 MiB。两个数和 `llama-server` 日志里 `llama_kv_cache: size =` 那一行完全相同（`reports/t1-cache/kv_cache.md`）。前缀缓存一侧：DeepSeek Flash 第一次调用 1,358 个输入 token 里命中 1,152 个，就是别的运行留下的同一段 system + 工具定义；把工具顺序打乱以后只命中 384 个，正好是 system prompt（1,424 个字符）那么长，说明 DeepSeek 拼请求时 system 在工具定义前面。

## 4. 为什么这样设计

**为什么 agent 比聊天更依赖缓存**：一次运行要发上百次请求，每次都带着越来越长的同一段历史；输入 token 远多于输出 token，省下的正是输入这部分。**为什么时间戳不能放在 system 开头**：前缀缓存只认「从第一个 token 起完全相同」，开头一变，后面全部失效；同样的时间串放在最后一条消息末尾，只丢最后那一段。**为什么不在循环中途增删或重排工具**：工具定义在 system 之后、对话之前，一改就让全部对话历史失效（Manus 因此用「遮蔽」代替「删除」）。**GQA 为什么重要**：KV cache 的大小和 KV 头数成正比，qwen3:8b 用 8 个而不是 32 个，同样的上下文只占四分之一，16K 上下文的 f16 cache 从 9,216 MiB 降到 2,304 MiB，否则比模型权重（约 5.2 GiB）还大。**为什么用服务端日志而不是 `ollama ps`**：`ollama ps` 的 SIZE 是 Ollama 对整个加载的估计，16K 到 32K 时它只涨了 906 MiB，KV 实际多分配了 1,224 MiB。

## 5. 实际数字

DeepSeek Flash，thinking 关，horizon 120，同一批 10 个 eval 种子（`reports/t1-cache/costs.md`、`compare.md`、`hit_rate_by_step.png`）：

| 组 | 命中率（按 token） | 每条运行费用 | 比 base |
|---|---|---|---|
| base：从不压缩 | 0.93 | 0.0121 美元 | — |
| ts-prefix：时间放 system 开头 | 0.03 | 0.0572 | +373% |
| ts-suffix：同样的时间放最后一条消息末尾 | 0.88 | 0.0143 | +18% |
| tool-shuffle：每次打乱工具顺序 | 0.15 | 0.0516 | +326% |
| trim-tight：预算 4000，平均每条 trim 7.7 次 | 0.80 | 0.0157 | +30% |

ts-prefix 里命中率超过一半的 18 次调用，时间串都和上一次调用相同（两次调用落在同一秒）。10 个种子下，几组在控温、交报告、报告正确上都看不出差别：这些改动只改钱，不改行为。延迟没有随命中率下降而明显上升（中位数都在 1.0–1.4 秒），但各组是在当天不同时段跑的，服务端负载不同，延迟不能直接比。

## 6. 面试会追问的四个问题

1. **为什么 agent 场景比聊天更依赖缓存命中？** 请求次数多、每次都带完整历史、输入远多于输出；本仓库 base 组 93% 的输入 token 命中，一旦打破（ts-prefix）同样的运行贵 4.7 倍。
2. **哪些写法会让缓存失效？为什么不在循环中途增删工具？** 前缀里任何一处变化都让它之后的部分失效：system 开头的时间戳（命中率 0.03）、重排工具（0.15）、压缩改写历史（0.80）；放在末尾的变化只丢最后一段（0.88）。工具定义排在对话前面，改它等于丢掉整段对话历史。
3. **推理框架怎么判断一段前缀已经算过？KV cache 占多少显存？** 按块哈希：每块的哈希包含它前面所有块，所以哈希相同就说明从开头到这一块完全相同，只缓存满块（vLLM 的做法；DeepSeek 没有公开实现，但本仓库 17,962 次调用里有 17,951 次报告的命中数是 64 的倍数，像是按 64 个 token 一块缓存）。显存按「层数 × KV 头数 ×（key 维度 + value 维度）× 每个数的字节数 × token 数」算，qwen3:8b 在 16K 上下文下 f16 是 2,304 MiB、q8_0 是 1,224 MiB，和服务端日志一致。
4. **你的压缩逻辑和缓存是什么关系？量出来是多少？** 压缩为了让上下文放得下，但每压缩一次就改写前缀：预算 4000 时 window 每条运行 trim 7.7 次，命中率从 0.93 降到 0.80、费用多 30%；summary 模式命中率 0.67、费用接近翻倍（`docs/zh/compaction.md`）。在 1M 窗口的服务上，这个任务长度下不压缩最便宜；压缩只该在真的放不下时做，并且尽量少做、改写点尽量靠后。
