# 任务清单（TodoWrite）：放在 harness 里，而不是放在对话里

## 1. 它解决什么问题，它是什么

**任务清单（task list，Claude Code 里叫 TodoWrite）**：模型自己维护的一份显式待办表，每项有 `id`、`content`、`status`（`pending` / `in_progress` / `completed`），同一时间最多一项进行中。它解决的问题是：长任务里，模型在几十步之后忘了还有哪些事没做。本仓库的直接证据：DeepSeek Flash（thinking 关）在 horizon 60 的 30 条 eval 运行里，**没有一条调用 `finish` 交报告**；qwen3:8b 的实验里 249 个报警中 195 个超时确认。这些都不是不会做，而是忘了做。

出处：learn-claude-code 第 s05 章 TodoWrite（清单进度可见、可纠正，同一时间一项进行中；清单久未更新时提醒）[repo](https://github.com/shareAI-lab/learn-claude-code)；Anthropic《Effective harnesses for long-running agents》用 feature list 和 progress 文件让新上下文窗口知道做到哪了 [原文](https://www.anthropic.com/research/effective-harnesses-for-long-running-agents)；Manus《Context Engineering for AI Agents》里 todo.md 的 recitation（把目标反复写到上下文末尾）[原文](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus)。

## 2. 结构：清单存在哪、什么时候回到对话里、提醒从哪进来

```mermaid
flowchart LR
  subgraph model[模型看到的对话 LLMAgent.st.messages]
    sys[system prompt 不变]
    intro[新会话开场 user 消息]
    inj[清单注入消息]
    trim[_trim 留下的说明消息 + 清单]
    tool[tool 结果 + 警告]
  end
  subgraph harness[harness 状态]
    tb[BaseToolBox.todo\n+ todo_written_at]
    cp[(checkpoint\ntools.todo)]
  end
  M[模型] -- todo_write 调用 --> tb
  tb -- to_dict 每步存档 --> cp
  tb -- harness_view() --> obs[Observation.harness]
  obs -- act(): 新会话第一步 --> inj
  obs -- _trim() --> trim
  tb -- notices(step): 15 步没更新且有未完成项 --> warn[RunState.warnings]
  warn -- _absorb() 和 LOOP 警告同一通道 --> tool
```

对应代码：工具和校验在 `tools.py`（`TodoWriteArgs`、`BaseToolBox.todo_write / todo_read / harness_view / notices`）；每步把 `toolbox.harness_view()` 放进 `Observation.harness`，把 `toolbox.notices(t)` 加进警告，在 `runner.py` 的 `_step`；放回对话在 `agents/llm.py` 的 `act()`（新会话第一步）和 `_trim()`（说明消息里）。开关是 variant：`todo`（清单 + 注入 + 提醒）、`todo_noremind`（清单 + 注入，没有提醒）。都不开时，工具列表、请求、记录、存档与改动前逐字节一致（三条固定运行的哈希对比）。

## 3. 用这段代码走一遍

`tests/test_todo.py` 里的运行：第 0 步模型调用 `todo_write`，两项（确认报警 in_progress、交报告 pending）。这一步和其他工具一样占一步，工厂时间照样前进。清单写进 `BaseToolBox.todo`，随第 0 步的 checkpoint 一起提交。第 12 步会话边界，`start_session` 把对话清空成 system + 开场消息，并标记 `todo_inject`；同一步的 `act()` 先把「Your task list, kept by the harness across the reset」加在开场消息后面，再处理上一步的警告。这条注入不占步数（运行仍是 30 条步记录）。如果中途对话超预算，`_trim` 删掉旧消息，说明消息里附上当前清单。若 15 步都没再写清单且还有未完成项，`notices()` 产生一条 `REMINDER`，第 16 步的观察里模型看到它。进程在第 13 步后被杀，续跑时清单从 checkpoint 读回，事件日志与不中断的运行完全相同。

## 4. 为什么这样设计

**清单不放进 system prompt。** system prompt 和工具定义在请求最前面，是服务端前缀缓存（prefix cache / KV cache）能复用的部分。清单每次变化都改 system prompt，等于每次都让整段前缀失效，下一次调用按未命中价计费。本仓库的 DeepSeek 运行里，缓存命中的输入价是未命中的约 1/50（`deepseek-prices.json`），Manus 原文也把「保持前缀稳定、上下文只追加」列为第一条。所以清单只在两处回到对话：会话重置后（反正前缀已经从头开始）和 trim 之后（被删的位置之后本来就要重算），都在已经断开缓存的地方，不额外断开。**为什么要提醒，而不是只靠工具描述。** 工具描述只在请求开头出现一次，几十步后它离模型当前要做的决定很远；提醒出现在最新的观察里。`todo` 和 `todo_noremind` 两组的对照，就是在量提醒本身的作用。**为什么写清单占一步。** 规划不是免费的：在这个任务里每一步都是工厂时间，量出规划占了多少步（`todo_steps`），才能说清单的收益是否值这个代价。

## 5. 实验与结果

DeepSeek Flash，thinking 关，rich 工具，horizon 60。设计这些杠杆时看过 eval 种子 0-29 的运行，所以结论按 30-59 这半边判断，方案见 `reports/deepseek/PLAN-2.md`，数字来自 `reports/deepseek/planning-heldout.md` 和 `summary.md`。**清单没有让 Flash 交报告**：60 条里 57 条写了清单，常见的一项就是「Call finish(report) at end of shift」，它一直标成 pending 到运行结束；提醒发了 141 次；留出那半边交报告 0/30，和不加清单一样（0/30），去掉提醒也是 0/30；控温 16/30 对 13/30，检验判不出差别。清单占的步数平均每条约 3.5 步。**缺的是「现在该收尾了」这个信号**：结束前 5 步的一条提醒（variant `deadline`）把交报告从 0/30 提到 13/30（McNemar p < 0.001）。所以这个模型的问题不是忘了有交报告这件事（清单里写着），而是不知道什么时候到了。这条结论只对 Flash 和这个任务成立；qwen3:8b 的失败在报警和控温，要另外量。

## 6. 局限

清单只解决「忘了」，不解决「不会」：控制住温度靠的是读数和动作的时机，清单帮不上。提醒间隔固定 15 步，没有扫参数。只在一个模型和一个任务族上量过；换模型要重新量，这正是「同一个 harness 杠杆对不同模型作用不同」要回答的问题。
