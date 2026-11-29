# 坏样本资料库（bad-case library）

## 1. 它是什么、解决什么问题

**定义**
- **坏样本（bad case）**：系统已经做错的一条具体记录，带完整轨迹（trace）：输入、每一步调用、最后的结果。
- **坏样本资料库**：把坏样本按**失败类型**整理，一种失败类型一个文件，放在 `badcases/<场景>/<编号>.json`。

**解决的问题**
- 同一类错不用每次从头排查。看过一次的轨迹、归过一次的因，都留在库里。
- 每一类错都写清四件事：错在哪一层、根因是什么、怎么修的、用哪条测试保证它不再回来。
- 反应器、租赁、量化、代码动作四个场景共用同一套字段和分类，可以跨场景比较。

这套做法来自业内的误差分析（error analysis）：读轨迹，每条写一句「第一个出错的地方」（开放编码 open coding），再把这些句子归成能计数的失败类型（轴向编码 axial coding）。资料库就是轴向编码的结果，加上修法和回归测试。

## 2. 蓝图：一个条目由哪几部分组成

| 字段 | 含义 | 来源 |
| --- | --- | --- |
| `id`、`family`、`title` | 编号、场景（reactor / rental / quant / code_actions）、一句标题 | |
| `definition` | 一句话定义，别人照着能判断一条记录算不算这一类 | 轴向编码的要求 |
| `layer` | 错在哪一层，见第 3 节 | JD 的归因五类，加 harness、infra |
| `maps_to` | 对应 MAST、TRAIL 里的类别名；测量层的错这两套没有，写 null | MAST、TRAIL |
| `examples` | 每个例子写：哪个实验组（arm，`batch`）、第几个种子、哪张工单、第几步，以及谁错（`who`）、什么时候（`when`）、为什么（`why`） | Who&When |
| `evidence` | 有多少、多严重，来自哪份报告 | |
| `root_cause`、`fix` | 根因；修在哪一层、改了什么、对应的提交 | |
| `regression_test` | 修好后用来防止复发的测试，写 pytest 的节点名 | |
| `status` | `open` 没修 / `fixed` 已修 / `reproducing` 修了但还会出现 | |
| `sources` | 报告和计划的路径 | |

数据流是这样的：

```
已存的运行（runs/hb.sqlite）
  → 读轨迹，逐条写「第一个出错的地方」（开放编码）
  → 归成失败类型，一类一个 JSON（轴向编码）
  → 按层修复（判题器 / 规则 / 环境 / harness）
  → 写回归测试，加进 tests/
  → scripts/badcases_check.py 检查条目合法、测试真实存在
```

## 3. 归因分层：先查测量，再怪 agent

| 层 | 定义 | 本项目的例子 |
| --- | --- | --- |
| 数据（data） | 任务本身的数据或说明有缺口 | 暂无 |
| 评分标准（rubric） | 判定「算对 / 算违规」的标准写错了，或者没在任务里说清 | 金额规则把正确的加减法当成编造；量化任务没说因子的方向 |
| 判题器（verifier） | 打分代码判错 | 「暂不可出租」没被认出；含糊回答拿满分；误判偏向一个实验组 |
| 环境实现（env_impl） | 模拟环境少了一环，正确做法走不通 | 看房时段被约满后，模拟租客不回话 |
| 真实轨迹（trajectory） | agent 自己做错 | 退租没出结算草稿就结案；看到的报警没写进报告 |
| harness | 包在模型外面的代码没给够支持 | 代码模式只列参数名，finish 全被拒；紧急报修没有提醒 |
| 基础设施（infra） | 运行环境、限流、宕机 | 暂无 |

顺序很重要。2026-11-29 的租赁排查里，最大的一块「失败」其实在判题器和评分标准这两层：
- 旧的金额规则在基线组变成扣分，在代码校验组只是让 agent 重写一遍；
- 于是代码校验组显得改进很大，修正后差别就不显著了。

MAST 和 TRAIL 都只标 agent 一侧的错，所以测量层的条目 `maps_to` 写 null。这正是这个库补上的部分。

## 4. 每一条怎么收口

- `fixed` 和 `reproducing` 的条目，必须写出回归测试和修复的提交。
- `scripts/badcases_check.py` 检查四件事：
  - 字段齐全、枚举合法；
  - 编号和文件名一致；
  - 每个回归测试在测试集里真实存在，用 `pytest --collect-only` 收集出来核对；
  - 每个提交在 git 历史里真实存在。
- `tests/test_badcases.py` 在 CI 里跑这个检查。
- 有两个条目原本没有对应的测试，测试也写在这个文件里：
  - **误判偏向一个实验组**：同一条正确的「合计」回复，旧规则下在基线组被记违规、在代码校验组被拦下重写；新规则下两组都不出问题。
  - **量化任务说清因子方向**：任务说明里必须写「因子值越高，预期收益越高」。

运行：

```bash
python scripts/badcases_check.py --table   # 检查并列出所有条目
python -m pytest tests/test_badcases.py
```

## 5. 现在库里有什么

| family | id | layer | status | regression test |
| --- | --- | --- | --- | --- |
| code_actions | finish-refused-untyped-functions | harness | fixed | test_code_schema_shows_nested_types_and_names_only_without_it |
| quant | factor-direction-unspecified | rubric | fixed | test_the_quant_task_says_which_way_a_factor_points |
| quant | look-ahead | trajectory | fixed | test_pit_guard_refuses_future_reads_and_the_quarter_end_field_with_the_reason, test_the_truncation_test_catches_future_reads_and_the_quarter_end_field_only |
| reactor | unfinished-runs | harness | open | - |
| reactor | seen-not-copied | trajectory | reproducing | test_complete_sends_back_a_report_that_leaves_out_a_ledger_alarm_and_strips_alarm_id |
| rental | amount-rule-rejects-arithmetic | rubric | fixed | test_rental_v2_takes_sums_and_net_amounts_of_cited_records, test_rental_v2_wants_the_parts_of_a_total_written_out, test_naive_fabrications_are_still_caught_under_rental_v2 |
| rental | differential-measurement-error | verifier | fixed | test_one_wrong_rule_penalised_base_and_only_rewrote_code_under_v1 |
| rental | hedge-passes-judge | verifier | fixed | test_no_shortcut_scores_like_careful |
| rental | judge-let-room-phrasing | verifier | fixed | test_judge_v2_reads_a_let_room_reply_in_its_usual_phrasings, test_judge_v2_does_not_take_in_rent_alone_as_let |
| rental | move-out-without-settlement | trajectory | open | - |
| rental | tickets-left-open | harness | open | - |
| rental | urgent-repair-late | harness | open | - |
| rental | viewing-hour-taken-no-tenant | env_impl | open | - |
| rental | waiver-refused-not-escalated | trajectory | reproducing | test_guided_refusals_name_the_allowed_path_only_with_rules_guided |

## 6. 加一条新条目

1. 读这类错的轨迹，至少一条，写下「第一个出错的地方」。
2. 判断它属于哪一层，先排除判题器和评分标准。
3. 复制一个同场景的 JSON，填字段。不知道的编号写 null，不要猜。
4. 修好以后，补回归测试，把状态改成 `fixed`；修了还会出现，就写 `reproducing`。
5. 跑 `python scripts/badcases_check.py`，确认没有问题。

## 7. 主动去找新的坏样本

只靠已经出错的记录，只能找到碰巧发生的错。主动去找有两种做法：

- **CheckList 的三种测试**：
  - 最小功能测试（MFT）；
  - 不变性测试（INV）：意思不变、只换说法，结果应该一样。「不可出租 / 暂不出租」就是一个本该做的不变性测试；
  - 方向测试（DIR）：输入朝某个方向改，结果应该跟着往那个方向变。
- **正对照（positive control）**：租赁的 `hack_*` 作弊策略，每个只走一种捷径。判题器必须让它们的分数低于 careful，见 `reports/t18-rental/PLAN-4.md`。

## 参考

- Hamel Husain、Shreya Shankar，误差分析（error analysis）的做法：开放编码、轴向编码。https://hamel.dev/blog/posts/evals-faq/why-is-error-analysis-so-important-in-llm-evals-and-how-is-it-performed.html
- MAST：Why Do Multi-Agent LLM Systems Fail?（UC Berkeley，NeurIPS 2025），14 种失败类型。https://arxiv.org/abs/2503.13657
- TRAIL：Trace Reasoning and Agentic Issue Localization（Patronus AI），推理、执行、计划三大类的分步标注。https://arxiv.org/abs/2505.08638
- Who&When：Which Agent Causes Task Failures and When?（ICML 2025），每条失败标出谁错、哪一步、为什么。https://github.com/ag2ai/Agents_Failure_Attribution
- CheckList：Beyond Accuracy: Behavioral Testing of NLP Models with CheckList（ACL 2020）。https://github.com/marcotcr/checklist
