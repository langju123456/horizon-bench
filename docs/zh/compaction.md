# 上下文压缩（context compaction）的三种做法

## 1. 它解决什么问题，它是什么

**上下文压缩（context compaction）**：对话超过上下文预算时，harness 改写已有的消息，让后面的请求放得下。它解决的问题是：长任务的对话一直变长，超过模型窗口会直接报错，接近窗口时又变贵、变慢。三种做法丢的东西不同：`window` 删掉旧消息、留一份确定性摘要；`micro` 不删消息，只把旧的工具结果换成一行占位符；`summary` 多调一次模型，把要删的部分写成结构化摘要。

出处：learn-claude-code 第 s08 章 Context Compact（先便宜后昂贵的多层压缩，旧工具结果换占位符，超过阈值再整段摘要）[repo](https://github.com/shareAI-lab/learn-claude-code)；DeepSeek Harness 的 compaction 子系统文档（压缩操作用日志事件包住，崩溃后可恢复）[repo](https://github.com/deepseek-ai/deepseek-harness)；Manus《Context Engineering for AI Agents》（大块观察写到外部、上下文里只留能找回原文的引用；保持前缀稳定）[原文](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus)。

## 2. 结构：三种模式在 `act()` 里的位置

```mermaid
flowchart TD
  A[act: 吸收上一步结果] --> B{估算 token > 预算?}
  B -- 否 --> CALL[_call_model 正常请求]
  B -- 是, micro --> M[_micro_compact: 旧 tool 消息内容换占位符\n事件 replace, 不占步]
  M --> B2{仍超预算?}
  B2 -- 否 --> CALL
  B2 -- 是 --> W
  B -- 是, window --> W[_trim: 保留 system + 最后 N 条\n事件 trim, write_note 占一步]
  B -- 是, summary --> S[_summary_compact: 多调一次模型\n事件 summary_request]
  S -- 摘要合法 --> S2[摘要替换被删部分\n事件 trim, write_note 占一步, 记录里有这次调用的 token 和费用]
  S -- 失败或不合法 --> W
```

代码在 `agents/llm.py`（`act`、`_cut`、`_trim`、`_micro_compact`、`_summary_compact`）和 `compaction.py`（占位符、`ContextSummary` 字段、`summary_payload` 请求构造、`parse_summary`）。开关是 `--compaction window|micro|summary`，默认 `window`，默认值不写进 spec，所以旧运行的 spec、请求、记录不变。

## 3. 用这段代码走一遍

`tests/test_compaction.py` 里，模型每次回复两个并行工具调用，预算设小让压缩频繁发生。`micro`：超预算时，除最新 3 条以外的 tool 消息内容变成 `[step 0 read_sensor result omitted to fit the context; call the tool again if you need it]`。消息一条不删，所以每条 tool 消息前面仍是发起它的 assistant 消息；保留线正好落在一对并行调用中间也不会产生孤立的 tool 消息（API 会直接拒绝孤立的 tool 消息）。`summary`：要删的部分被 `transcript()` 写成纯文本，连同固定的 `SUMMARY_SYSTEM` 发给模型；回复里的 JSON 用 `ContextSummary` 校验（执行器设定、进行中的异常及开始步、未确认报警、观察到的扰动及步数、已写笔记键），合法就替换被删部分并存入笔记 `context_summary`；回复不是 JSON 或字段类型不对，就退回 `window`，记录里写 `compaction_error`，这次失败调用的 token 照样计费。

## 4. 为什么这样设计

**各自丢什么。** `window` 丢掉被删消息的原文，只留工具名、参数和结果前若干字符；`micro` 丢掉旧工具结果的原文，但保留每次调用的步数和工具名，模型知道去哪里重新读；`summary` 丢掉原文，留下模型挑出的事实，挑错或漏掉就找不回来（所以要校验字段，并在失败时退回）。**为什么 `micro` 不占步，`summary` 要花一次调用。** `micro` 只是字符串替换，不需要模型参与；`summary` 要「理解」被删部分，只能让模型来写，这次调用有真实的 token、费用和时间，所以它记在 `write_note` 那一步的记录上（`compaction: summary`），总费用里算得到。**压缩和前缀缓存冲突在哪。** 服务端缓存的是请求开头未变的那一段；`window` 和 `summary` 改写了第二条消息，`micro` 改写了第一条被替换的 tool 消息，之后的部分都要按未命中重新计算。差别在改写点的位置和频率，所以实验量的是每种模式的缓存命中率和费用，而不是凭推理下结论。**为什么不需要压缩开始 / 结束事件。** DeepSeek Harness 用 start / end 事件识别做了一半的压缩；这里一次压缩属于一个步，步的事件、记录和 checkpoint 在同一个 SQLite 事务里提交，进程在压缩中途被杀，这一步什么都没留下，续跑从上一个 checkpoint 重做压缩，结果与不中断完全一致（`test_a_run_killed_inside_a_summary_compaction_redoes_it_on_resume`）。

## 5. 实验与结果

DeepSeek Flash，thinking 关，horizon 120，上下文预算 4000 估算 token，keep 24，10 个 eval 种子；`none` 组预算 1,000,000、从不压缩，作为参照；数字来自 `reports/deepseek/compaction.md`、`context-trim.md` 和 `summary.md`。缓存命中率（cache hit share）：`none` 0.93、`window` 0.80、`window` keep 8 0.88、`micro` 0.81、`summary` 0.67。每条运行费用：`none` 最低（0.0121 美元），`window` 0.0157，`micro` 0.0149，`summary` 最高（0.0291，比 `window` 多 85%）。原因可以从记录里直接看到：每压缩一次，下一次调用从改写点开始按未命中计费；`summary` 每条运行压缩 11.1 次，还要多付摘要调用本身；keep 8 每条只 trim 4.5 次（keep 24 是 7.7 次），所以命中率更高。`micro` 在 4000 的预算下单靠占位符常常放不下，平均每条仍退回 `window` 6.1 次。在 DeepSeek 这种 1M 窗口、命中价约为未命中 1/50 的服务上，这个任务长度下**不压缩反而最便宜**；压缩的价值在窗口真的放不下的时候。10 个种子下，几种模式在控温和报告正确率上都看不出差别。

## 6. 局限

上下文 token 用「字符数 / 4」估算，和服务端分词器实际计数有偏差（qwen3:8b 的实测比值见 `reports/context-check/report.md`），所以「预算 4000」是估算值。`summary` 的字段是为反应器任务定的，换任务族要重写字段。10 个种子只够描述，不够下显著性结论。
