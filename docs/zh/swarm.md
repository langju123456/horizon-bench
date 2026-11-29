# Swarm：并行 worker、私有工作区和乐观合并

## 1. 它解决什么问题，它是什么

T20 的做法是"每张工单一个子 agent"，CuP 份额比单 agent 低 0.28（95% −0.39 到 −0.16）。那一版的子 agent 一个接一个跑，每次子 agent 调用都占一个世界步，所以这个损失不可能来自写冲突。剩下两个解释：一是步数被子 agent 开销吃掉，工单没人做（步数饥饿）；二是每个子 agent 从空白上下文开始，看不到这一班已经知道的事。

**Swarm** 换成并行：代码写的编排器给每张已到达的工单建一个任务，同时最多跑 4 个 worker。同一步里不管有几个 worker 在跑，这一班只花一步。并行又带来 T20 没有的问题：两个 worker 可能同时改同一个房间、合同或账单。所以这里设两组对照：

- `naive`：worker 直接在共享的实时状态上操作；
- `merge`：每个 worker 在启动时拿一份快照，在快照里干活。它的写操作（包括 `request_approval`）只是提案，提交时由编排器合并：
  1. 版本检查：worker 读过或写过的资源，版本必须没变；
  2. 试运行重放：在实时世界的副本上按顺序重放这些写操作，把快照里拿到的记录 id 映射成实时世界分配的 id，并要求每一步结果和 worker 当时看到的一致；
  3. 通过就让副本成为实时状态，被写资源的版本加一；不通过就什么都不改，工单换一个新 worker、拿新快照重做（最多重试 2 次）。

出处：
- Anthropic《How we built our multi-agent research system》：orchestrator-worker 结构，worker 并行、各自有上下文、交回压缩后的结果 [原文](https://www.anthropic.com/engineering/multi-agent-research-system)；
- OpenAI Swarm / Agents SDK：agent 就是指令加工具，靠显式 handoff 交接 [repo](https://github.com/openai/swarm)；
- Kimi Agent Swarm（PARL）：延迟按关键步数（critical steps）算，不按总步数 [说明](https://www.kimi.com/en/help/agent/agent-swarm)；
- MAST《Why Do Multi-Agent LLM Systems Fail?》：14 种失败模式，用来给没做完的工单打标签 [论文](https://arxiv.org/abs/2503.13657)。

## 2. 结构

```mermaid
flowchart TD
  A[工单到达] --> Q[队列: 每张工单一个任务, 先到先做]
  Q --> S{活跃 worker 少于 4?}
  S -- 是 --> W[启动 worker\nmerge: 拿快照 world + toolbox]
  W --> STEP[每个世界步: 所有活跃 worker 并行调一次模型, 再按顺序执行工具]
  STEP --> R{submit_result 或预算用完?}
  R -- 否 --> STEP
  R -- 是, naive --> DONE[结果交给 lead]
  R -- 是, merge --> V{版本检查 + 重放一致?}
  V -- 是 --> C[副本变成实时状态, 被写资源版本加一] --> DONE
  V -- 否 --> RQ[放回队列, 新 worker 新快照, 最多重试 2 次] --> Q
  DONE --> L[lead 调一次模型写交班报告 finish]
```

代码在 `src/horizon_bench/swarm.py`：`Swarm.step` 负责并行调用模型，`_merge` 做版本检查和重放，`align`/`remap` 负责 id 映射，`write_set` 算出每个工具写了哪些资源，`mast_tags` 打失败标签。付费运行用 `scripts/swarm_run.py`，结果表由 `scripts/swarm_results.py` 生成。

## 3. 用这段代码走一遍

`tests/test_swarm.py` 里，两个 worker 在各自的快照里订同一个房间的同一个小时：

- `merge` 只提交一个预订。另一个 worker 版本冲突，换新快照重试，订到下一个小时（conflicts_version 1，retries 1，merges 2）。
- 同样两个 worker 放在 `naive` 的实时状态上：第二个预订被规则检查拒绝，但 worker 仍然报告"已解决"。
- 重放测试检查两件事：新 id 能映射对；结果变了就拒绝提交。

付费之前先用脚本化的谨慎策略跑了 30 个 dev 种子，不调模型，三种做法的 CuP 都是 1.000。merge 组提交 253 次，冲突 4 次，4 次都重试成功。这一步还查出 `request_approval` 原来没被重放，修掉之后才写的预注册计划 [PLAN.md](../../reports/swarm/PLAN.md)。

## 4. 结果（DeepSeek Flash，rental，10 个种子，按种子配对）

| 对比 | CuP 份额差 | 95% 区间 |
| --- | --- | --- |
| merge − naive | +0.012 | −0.058 到 +0.094 |
| merge − 单 agent | −0.060 | −0.138 到 +0.012 |
| naive − 单 agent | −0.071 | −0.217 到 +0.057 |
| T20 子 agent − 单 agent | −0.280 | −0.388 到 −0.160 |

- **合并没起作用，因为根本没有冲突。** merge 组 86 个 worker 有 85 个提交成功，版本冲突和重放冲突都是 0；naive 组也没有违规。预注册的"合并解决共享状态问题"不成立。
  - **没有冲突是世界本身决定的。** 工单生成器给每张工单分配一个不同的房间：`RentalWorld._pick` 只从还没用过的房间里抽（`used` 集合），`_tickets` 和 `_graded_tickets` 都这样。唯一共用房间的是看房跟进单，而它要在母单回复之后两步才到。所以无论时间怎么排，两个 worker 都没有共同的房间、租客、合同或账单可抢。
  - **这一点也适用于 T20。** T20 的解读说"工单之间共享房间、合同和审批"，在这个生成器里并不成立。这又多了一条理由，说明 T20 的损失不是来自共享状态。
  - **merge 和 naive 在这里等于同一个 swarm 跑了两遍。** 没有冲突时，merge 提交的就是 naive 实时做的事，两组的差 +0.012 只是 10 个种子下的随机波动。
  - **真有冲突时，合并是起作用的。** 脚本检查里 253 次提交有 4 次冲突，4 次都重试成功；单元测试里两个 worker 订同一房间同一小时，也是这个结果。
- **swarm 把 T20 的损失补回了大部分。** −0.060 高于 −0.12，区间也不和 T20 的区间重叠，所以预注册的"swarm 补回 T20 损失"成立。从 −0.28 回到 −0.06，补回了约 0.22。
  - **原因是步数，这个设计同时改了两处。** T20 里子 agent 一个接一个跑，编排器本身也是模型，它每次记账调用都占一步。swarm 里 worker 并行，编排器是代码，不占步。两处都是步数开销，所以结果支持"步数饥饿是 T20 的主因"，但这次没法拆开哪一处更重要。
  - **还不能说完全没有损失。** 区间下限是 −0.138。
- **关键步数**：merge 组平均 32.4 个关键步，对应 66.9 次 worker 调用，约 2.1 倍。这一班在第 38.8 步收工，单 agent 是第 51.3 步。工单到第 36 步才到齐，所以加速比上不去。
- **还丢在哪里**：merge 组共 19 张工单没按规则做完：
  - 8 张 FM-3.3：worker 报告已解决，实际没做完；
  - 8 张 FM-3.1：worker 把工单退回或升级了；
  - 3 张 FM-1.5：14 次调用的预算用完了。

  - **交班成功**：swarm 两组都是 0/10，单 agent 是 2/10。不过单 agent 也有 6 次没把工单做完（`all_tickets_done` 失败）。
  - **原因只是猜测**：FM-3.3 这类"报告已解决、其实没做完"，和 T20 的第二个候选原因对得上（worker 从空白上下文开始，说"做完了"也没人核对）。但这次的数据没法把它和普通的 agent 出错区分开。
  - **下一步（这里还没测）**：用提前收工省下的约 21 步做一轮 lead 复核，把报告已解决、但实时状态对不上的工单放回队列。
- **费用**：每次 swarm 运行 $0.0154，单 agent $0.0123；20 次付费运行一共 $0.307。
- **还没回答的问题：合并到底比实时状态好不好。** 要回答它，需要一个"有写冲突"的设置，要改两处：
  1. 生成器允许多张工单共用记录，比如同一租客的报修加账单咨询，或者同一房间的两张看房单；
  2. 裁判对每张工单的预期现在是建单时就算好的，要改成按处理时的状态重新算。不改的话，同一小时的第二张看房单会被按"没人订过"来判。

  这两处改动都要先过脚本检查，才能跑付费实验。

完整表格和说明见 [results.md](../../reports/swarm/results.md)。
