# 双 agent 按节奏分工：控制员和值班长

## 1. 它解决什么问题，它是什么

**多 agent 协作（multi-agent）**：把一个任务拆成几个角色，每个角色是一个独立的模型调用循环，有自己的上下文、提示词和工具，角色之间用消息通信。这里要解决的问题是：单个模型同时做两种节奏完全不同的事，一种是每一步都要盯的温度控制，一种是隔一阵才需要处理的报警、笔记和最终报告。本仓库的单 agent 运行里，qwen3:8b 报警大量超时，DeepSeek Flash 从不交报告。按节奏拆成两个角色，测的是「节奏冲突」是不是失败原因之一。

出处：learn-claude-code 第 s15–s17 章（lead 协调、用 JSONL 收件箱传消息、协议消息类型、自治 agent 领任务）[repo](https://github.com/shareAI-lab/learn-claude-code)；Anthropic《How we built our multi-agent research system》（多 agent 系统的 token 消耗约为聊天的 15 倍，适合能并行、广度优先的任务，强依赖、共享上下文多的任务不适合）[原文](https://www.anthropic.com/engineering/multi-agent-research-system)。

## 2. 结构：调度、两个角色、收件箱和 checkpoint

```mermaid
sequenceDiagram
  participant R as runner 每步一次
  participant P as MultiAgentPolicy
  participant C as controller（LLMAgent）
  participant S as supervisor（LLMAgent）
  participant T as toolbox（inbox）
  participant DB as SQLite 一个事务
  R->>P: act(obs, 第 t 步)
  P->>P: obs.result 属于上一步行动的角色，先存进 stash
  P->>P: schedule(t)：每 K 步和会话最后 3 步给 supervisor，其余给 controller
  P->>T: 读 harness_view().inbox，取 id 大于该角色 delivered 游标的消息
  P->>S: 未读消息经警告通道交给该角色，delivered 游标前移
  S-->>P: 一次工具调用（越权就改成无效动作）
  P-->>R: Action（meta 带 role）
  R->>T: 执行；send_message 往 inbox 追加一条，id 加一
  R->>DB: 这一步的记录 + 事件（带 role）+ checkpoint（含 inbox 和两个游标）同一事务提交
```

代码在 `agents/multi.py`（`schedule`、`ROLE_TOOLS`、`MultiAgentPolicy`）、`tools.py`（`send_message`、`inbox`）、`events.py`（按 role 分开重建两段对话）。

## 3. 用测试里的运行走一遍

`tests/test_multi.py`：K=4，第 0–2 步是 controller，第 3 步是 supervisor。controller 第 0 步 `send_message(to=supervisor, "feed looks low")`，消息 #1 进 inbox。第 1 步 controller 试着调用 `get_alarms`，被改成无效动作（「the controller may not call get_alarms」）；supervisor 第 3 步试着调用 `set_coolant`，同样被拒。第 3 步 supervisor 第一次行动，看到「MESSAGES from the controller: #1 (step 0): feed looks low」，它的 delivered 游标变成 1。进程分别在第 3 步提交前（supervisor 的模型调用中途）和提交后被杀，续跑后 supervisor 的对话里这条消息都恰好出现一次。两个角色的 token 加起来等于整次运行的 token，两段对话都能从事件日志逐字节重建。

## 4. 为什么这样设计

**为什么按节奏拆角色。** 温度控制要每一步看、及时动；报警和报告可以批量处理。放在一个上下文里，两类信息互相挤占，模型也容易一直读、不动手。**权限为什么按角色划。** controller 只能读温度和动执行器，supervisor 只能处理报警、笔记和报告；越权调用算无效动作。这样出了问题能说清是哪个角色做的，也防止 supervisor 在没盯温度的情况下去动阀门。**恰好一次投递怎么做到。** inbox 只追加、id 单调递增，存在 toolbox 里；每个角色「投递到哪了」的游标存在 policy 状态里。两样都在这一步的 checkpoint 里，和这一步的记录在同一个 SQLite 事务里提交。进程在提交前被杀，投递和游标一起回滚，续跑时重新投递一次；提交后被杀，游标已经前移，不会再投递。这和 T8 的「事件与存档同一事务」是同一个道理：两件必须一起成立的事放进一个事务。如果收件箱放在别的进程或数据库里（T14 的多会话服务），就需要消息表加唯一约束、消费方按 id 去重，也就是「至少一次投递 + 去重」。**调度为什么写成纯函数。** 谁在第几步行动只取决于步数、K 和会话长度，崩溃续跑后不需要恢复任何调度状态。**多 agent 的代价。** 两个上下文各带一份 system prompt 和工具定义，各自的历史互相看不到，需要的信息要靠消息转述；实测 token 和费用见第 5 段。

## 5. 实验与结果

DeepSeek Flash，thinking 关，horizon 60，eval 种子 0-29，按种子和单 agent（`ds-flash-h60`）配对（方案 `reports/t5-multi-agent/PLAN.md`）。**按节奏拆开，慢的那件事反而做坏了**：报警超时比例从 0.12 升到 0.84（K=4）和 0.94（K=8），区间都远离 0；30 条运行合计 121 个报警里 102 个超时。原因从记录里能直接看到：supervisor 的 570 步里有 288 步在读传感器，只有 92 步查报警、97 步确认报警，而且一次 `finish` 都没调用，交报告 0/30。**控制略好，但只有 K=8 的区间离开 0**：控温 17/30、21/30（对 15/30，检验判不出差别），温度在带内的比例 K=8 时 +0.09 [+0.03, +0.14]。**代价不大**：每条运行多约 9%（0.0055 → 0.0060 美元），controller 用了约 146 万 token、supervisor 40 万（30 条合计），平均每条发 2.6–2.9 条消息。结论：把慢节奏的事交给一个「隔几步才轮到一次」的角色，不等于它会去做这件事；它照样先去读温度。真正有效的是 T10 的做法：快回路交给代码，模型只剩慢节奏的事。

## 6. 面试追问与局限

**agent 之间怎么通信，怎么保证不丢不重？** 见第 4 段：同一事务里的只追加收件箱加消费游标；跨进程时改成至少一次加按 id 去重。**角色权限怎么划？** 按职责给工具集，越权即无效动作。**什么时候值得用多 agent？** 见第 5 段的实测：多花的 token 换来了什么、换不来什么。局限：只有两个固定角色；工厂一步只接受一个动作，两个角色不能并行；调度是固定规则，不是由模型协商。
