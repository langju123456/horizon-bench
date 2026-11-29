# 子 agent（subagent）：独立上下文做一件事，只把结果交回

## 1. 它解决什么问题，它是什么

**子 agent（subagent）**：主 agent 把一件边界清楚的事交给另一个模型调用循环去做，这个循环有自己独立的消息列表，做完只把结构化结果交回主 agent。它解决两个问题：一是主上下文膨胀，查资料、翻历史这类中间过程不进主对话；二是交接，长任务里上下文会被清空，必须有人在清空前把关键状态写下来。本仓库的直接证据：qwen3:8b 每次会话重置后都会先读笔记，但四组里三组几乎从不写笔记，交接等于空白。

出处：learn-claude-code 第 s06 章 Subagent（子 agent 用独立的 messages 做完一件事，只交回结果；生产版的 fork 模式要求前缀逐字节一致，以便共享 prompt cache）[repo](https://github.com/shareAI-lab/learn-claude-code)；Anthropic《How we built our multi-agent research system》（子 agent 各自有独立上下文，把最重要的内容压缩后交给主 agent）[原文](https://www.anthropic.com/engineering/multi-agent-research-system)。

## 2. 结构

```mermaid
flowchart LR
  M[主 agent 一步: 调用 delegate kind task] --> TB[BaseToolBox.delegate]
  TB --> SVC[SubagentService.delegate]
  subgraph sub[子 agent 独立循环 最多 6 轮]
    S0[独立 messages: 子 agent system + 任务] --> S1[模型调用]
    S1 --> RO[只读工具: read_sensor get_alarms read_notes\n在 toolbox 副本上执行]
    S1 --> RH[read_history: store 里 agent 当时调用了什么 看到了什么]
    RO --> S1
    RH --> S1
    S1 --> SUB[submit: 按 HandoffNote 或 ReviewAnswer 校验]
  end
  SVC --> sub
  SUB -- 合法 --> R[一条工具结果回到主对话\nhandoff 另存为笔记 handoff]
  R --> M2[主 agent 下一步只看到这条结果]
  sub -. 全部中间消息 .-> REC[这一步的记录 subagent 字段\nsub_* token 与费用计入这一步]
  H[variant auto_handoff: harness 在每个会话结束前 3 步自己调用] --> SVC
```

代码在 `agents/subagent.py`（`SubagentService`、`HandoffNote`、`ReviewAnswer`、`RecordedSubagents`）、`tools.py`（`delegate`、`subagent_outcome`）、`runner.py`（`_history`、auto_handoff、`_add_subagent` 把子 agent 费用加进这一步）。

## 3. 用测试里的运行走一遍

`tests/test_subagent.py`：主 agent 在第 2 步调用 `delegate(handoff, ...)`。子 agent 的第一轮故意调用 `set_coolant`、`finish`、`delegate`，三个都被拒绝（「not available to a subagent」）；第二轮调用 `read_history` 和 `read_sensor`，第三轮 `submit` 一份合法的交接笔记。主 agent 下一次请求里只有这条 `delegate` 的工具结果，子 agent 的 system、它读到的历史都不在里面；子 agent 的 3 次调用、300 个输入 token 记在第 2 步的 `sub_*` 字段，这一步的费用 = 主调用 + 子 agent。进程在子 agent 第二次调用时被杀，第 2 步什么都没提交；续跑时整个委派重做，所有记录与不中断的运行一致。`auto_handoff` 下，harness 在第 7、17 步（每个 10 步会话结束前 3 步）自己运行交接子 agent，下一个会话第一次 `read_notes` 就读到了它。

## 4. 为什么这样设计

**为什么只给只读工具。** 子 agent 的任务是看和写总结，不是操作；给它执行器，就多了一个主 agent 看不到的决策者，出了事说不清是谁做的。只读工具还在 toolbox 的副本上执行，连「上一次温度读数」这种主 agent 依赖的内部状态都不会被它改掉。**为什么不允许递归。** 子 agent 再派子 agent，费用和调用次数没有上界，记录也会层层嵌套；这里 `delegate` 对子 agent 一律拒绝。**为什么 `read_history` 只给「当时看到的」。** 存储里还有隐藏的真实状态（用来判分），子 agent 读到它就等于作弊，交接笔记也会写进主 agent 本来不可能知道的东西。**为什么整个委派算一步。** 现实中子 agent 也要花时间；这里简化成一步，子 agent 内部的读数都看到这一步的工厂状态（在报告里写明）。**`auto_handoff` 是「代码决定」，`delegate` 是「模型决定」。** 交接这件事必须发生、时间点可以提前算出来（会话长度固定），就不该指望模型记得去做；而「要不要回顾历史回答一个问题」只有模型知道，交给它决定。实验里 `delegations` 一列量的就是模型实际有多少次选择委派。**为什么不做 fork 模式。** fork 让子 agent 继承主 agent 的完整前缀，好处是共享 prompt cache；代价是主上下文的所有内容都进入子 agent，和「独立上下文」的目的相反。这里子 agent 从空上下文开始，只有它自己的 system 和工具定义在多次交接之间重复，所以实测子 agent 的输入只有 61% 命中缓存（主 agent 是 93%），这是隔离的代价。

## 5. 实验与结果

DeepSeek Flash，thinking 关，horizon 120，每 40 步一次上下文重置，20 个 eval 种子（方案 `reports/t4-subagent/PLAN.md`，结果 `reports/t4-subagent/compare.md`）。**这个模型没有要修的交接问题**：不加任何机制时，重置后第一次读笔记读到内容的比例已经是 100%，Flash 自己会写笔记（qwen3:8b 不会）。**模型从不主动委派**：`delegate` 组 20 条运行里调用 0 次。**强制交接只增加花费**：`auto_handoff` 60 次交接全部成功产出合法笔记（平均每次 3.6 次子 agent 调用），但每条运行费用从 0.0120 美元涨到 0.0223 美元（+87%，多出的主要是子 agent 每次约 1,600 个输出 token），重置后 20 步内的控温比例 0.61 对 0.65、报警超时比例 0.27 对 0.36，都在噪声范围内。结论：交接机制是给「不写笔记」的模型准备的，用在 Flash 上只是花钱；它该进 qwen3:8b 的配置档，而不是所有模型的默认配置。这正是 T11「按模型配机制」要回答的问题。

## 6. 局限与面试追问

**子 agent 为什么能防止主上下文膨胀，结果怎么回去？** 中间消息留在它自己的列表里，主对话只多一条工具结果。**子 agent 能拿哪些工具，为什么限制？** 只读的三个加 `read_history` 和 `submit`，理由见第 4 段。**什么时候让模型决定、什么时候 harness 强制？** 必须发生且时间可预知的（交接）由 harness 强制；需要判断的（要不要回顾）交给模型。局限：委派算一步是简化；交接笔记的字段是为反应器任务定的；子 agent 和主 agent 用同一个模型，没有试「便宜模型做子 agent」。
