# Harness 机制地图（T20）

**是非题先答：horizon-bench 的 harness 机制已经覆盖全了吗？** 没有。十类常见机制里，以前测过六类左右；这次补上四个变体：上下文压缩、按工作项分派子 agent、模型路由、模型自检。补上以后每一类都有东西可测，但新的四个还没花钱跑，只有代码、测试和事先登记的计划。

## 1. 定义

**Harness（运行框架）**：包在模型外面的那层程序。它决定模型每一步看到什么、能调哪些工具、结果怎么回给模型、什么时候拦下来检查。模型本身不变，换的是这层程序。

**机制（mechanism）**：harness 里一个能单独开关的做法，比如「上下文超长时压缩」「交报告前检查」。这个项目里每个机制都是一个运行选项（variant，`--variant`）。不开这个选项，发给模型的请求和以前一模一样，所以旧的运行都能原样重放。

## 2. 蓝图：十类机制，各自测了什么

| 类别 | 以前测过 | 这次新增 |
| --- | --- | --- |
| 上下文管理（context management） | 滚动窗口、两种压缩；每个场景都有会话重置 | `ctx_compact`：结构化状态压缩，并跨重置带过去 |
| 记忆（memory） | agent 自己写笔记；T17 报告台账、引用稳定 id、完整性检查 | 由 harness 保管的状态，和 agent 的笔记互补 |
| 工具接口（tool interface） | 简版与富版返回；T16 代码动作、抢占、带类型的函数表 | — |
| 规划（planning） | 任务清单、截止提醒、步数预算提醒 | — |
| 子 agent（subagents） | T4 只读交接子 agent；T5 控制者加监督者 | `subagent_item`：每个工作项交给一个能动手的新上下文子 agent |
| 验证（verification） | T11 交前检查；T17 `mem_complete`；T18 `close_check`，后两个都是代码检查 | `self_check`：同样的检查点，换成模型来挑错 |
| 权限与审批（permissions） | T18 规则写进 prompt、代码拦、审批人、拒绝时指路 | — |
| 出错恢复（error recovery） | 参数错误回显、重复调用提醒、指路拒绝、抢占、三种运行时的崩溃恢复 | 拒绝和格式错误作为路由信号 |
| 缓存（caching） | 每次调用都记录前缀缓存命中 | 每个新机制都报告它对缓存命中的影响 |
| 路由（routing） | 每个模型调一套参数，但一次运行只用一个模型 | `route_pro`：默认用便宜模型，出现信号时转给强模型，每次运行有上限 |

## 3. 四个新变体分别是什么

**`ctx_compact` 结构化状态压缩**
- 上下文超出预算时，额外调一次模型（旁路调用 side call），把旧对话整理成一份状态：
  - 未完成的事项；
  - 事实，以及它们来自哪些记录 id；
  - 答应过别人的事；
  - 已完成的事项。
- 这份状态替换掉旧对话。会话重置时，这份状态带进下一段，代替原来「上下文清空、只剩笔记」。
- 系统提示和工具列表一个字节都不动，所以服务端缓存的前缀不受影响。这是 Manus 讲的上下文工程要点：缓存命中率是成本的关键指标。

**`subagent_item` 按工作项分派子 agent**
- 主 agent 变成编排者（orchestrator），用 `handle_ticket` 或 `handle_alarm` 把一个工作项交出去。
- 子 agent 在全新的上下文里，只拿这个工作项的工具：
  - 动别的工单会被拦下（OUT OF SCOPE）；
  - 做完提交一份结构化结果（结论、一句话说明、依据记录 id）。
- 编排者只看到这份结果，看不到子 agent 的过程。
- 子 agent 每调一次工具，照样算一步。

**`route_pro` 模型路由**
- 默认用 Flash。出现以下信号时，接下来几次调用转给 Pro：
  - 刚被代码拦下或被检查退回；
  - 模型没调工具，或参数格式错；
  - 正在处理难的工单类别（退租结算、减免、看房）。
- 每次运行转给 Pro 的次数有上限。

**`self_check` 模型自检**
- 交报告前、把工单标成已解决前，另调一次模型当审阅人（critic）：拿这条结论去对照上下文里的工具结果，挑出没有依据的地方。
- 有异议就先不执行，把异议退给 agent。每张工单、每份报告只审一次。

## 4. 一个接口、两个场景

只在一个场景里有效的结论，说明不了多少问题。所以新机制都写在接口上，不写死在某个场景里：

- **工作项（work item）接口**：只需要说明五件事：
  - 工作项叫什么；
  - 哪个参数指明是哪一项；
  - 子 agent 从哪个工具开始；
  - 编排者保留哪些工具；
  - 哪个动作算「结案」。

  已配置的场景：
  - 租赁：一张工单。
  - 反应器：一条报警。反应器在两条报警之间也要有人控制，所以编排者保留全部工具。
  - 量化：没有工作项，开 `subagent_item` 会直接报错。
- **完整性检查（completeness validator）**：反应器的 `mem_complete` 和租赁的 `close_check` 是同一个机制，都是交之前先核对缺什么，缺了退回。`self_check` 是同一个机制把代码换成模型，所以要对比的是「代码检查 vs 模型挑错」，两个场景各比一次。

**可迁移（transfer）的判定**：同一个机制在两个场景里方向一致，才算可迁移的结论；不一致就只算其中一个场景的结论，并写明原因。比如 Anthropic 说过，子 agent 在大家必须共享同一份状态的任务里效果不好。反应器的几条报警共享同一台设备的状态，所以子 agent 在反应器里不起作用，本身就是预期结果。

## 5. 计划怎么定的（详见 reports/t20-harness/PLAN.md）

- **预期**：每个机制先写下已发表的结论，当作事先登记的预期：
  - 子 agent：Anthropic 多 agent 研究系统，效果大幅提升，但 token 用量高很多。
  - 路由：FrugalGPT，级联能在质量相近时大幅省钱。
  - 自检：Huang 等 2023，没有外部反馈时，模型自我纠错往往没用甚至变差。
  - 压缩：Anthropic 和 Manus 的上下文工程建议。
- **小规模确认**：每个机制每个场景只跑 10 个种子，用来看方向对不对、花多少钱，不下显著性结论。
- **满功效**：最多留给一个机制，就是确认结果最好、我们真会推荐给租赁运营的那个。
- **还没解决的问题**：现在运行器按整次运行的模型给每一步定价，转给 Pro 的那些步会算便宜了。要先把定价改成「按实际回答的模型算」，`route_pro` 才能开跑。

## 6. 在这个项目里怎么看

- 代码：`src/horizon_bench/agents/mechanisms.py`，接入点在 `agents/llm.py`。
- 测试：`tests/test_harness_mechanisms.py`，用假模型测。逐项检查：
  - 每个机制只在选项打开时生效；
  - 不偷步；
  - 每次模型调用都计价；
  - 事件日志能逐个请求重建。

参考：
- [Anthropic：How we built our multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system)
- [Manus：Context Engineering for AI Agents](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus)
- [FrugalGPT](https://arxiv.org/abs/2305.05176)
- Huang et al. 2023, Large Language Models Cannot Self-Correct Reasoning Yet (arXiv 2310.01798)
- Anthropic, Effective context engineering for AI agents
- Anthropic, Effective harnesses for long-running agents
