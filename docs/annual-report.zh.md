# 年报任务族与回执实验（中文原文）

这几段原来在 README 顶部，整理 README 时原样移到这里。英文概述见 [README](../README.md#two-task-families)。

## 当前年报可靠性验证（2026-11-24）

D007在两份开发文档的四题上，严格引用通过由1/4到4/4；D009在核对原始PDF页图后的海螺水泥两题上由0/2到2/2，四条真实模型轨迹均可离线重放。D008因页码金标错误作废，记录仍保留。D009是确认性复验，不能称盲留出或通用PDF解析。

[三项目分工与架构](portfolio-contract.zh.md) · [D007结果](experiments/007-cell-bound-citations-results.md) · [D009协议与结果](experiments/009-source-page-validated-citations-results.md) · [D008作废原因](experiments/008-invalidated-source-page.md)

下方保留早期年报交接与工业反应器实验，样本和分母各自独立。


[三个项目做什么、怎样验收和接着做](portfolio-contract.zh.md)

## 年报交接任务

下一班接手一份已经改过口径的宁德时代年报稿，通过工具读取交接记录和原表摘录，提交最终期间、金额、单位、来源页与审阅人要求保留的原话。前一班的记录为预置模拟输入。这里有两个公开开发任务，分别从全年改到第四季度、从第四季度改回全年。

本机 Qwen3‑8B 在直接传中文后，用四次工具调用完成了第四季度任务；反向改回全年的任务用完步数。打开复盘页可同时看到正确稿和失败轨迹。[三种做法的结果](decisions/003-tool-observations.md) · [复盘页](../reports/tool-observations/review.html)

```bash
hb run --family annual_handoff --policy catalog --name annual-demo --variant handoff_full --horizon 12
hb report --name annual-demo
```

用 `--policy llm --model qwen3:8b --base-url http://127.0.0.1:11434/v1 --no-think` 可改用本地模型。
每条运行均可用 `hb replay <run_id>` 重放记录的动作。来源核对要求季度引用覆盖印刷页 11 的表头与页 12 的数据。[交接方式与验收](decisions/002-handoff-memory.md)

## 年报提交回执实验（D001）

`hb receipt-experiment --output runs/my-first-receipt-study` 以同一份公开 CATL FY2025 经营现金流工作稿比较四种超时后的处理策略与三种故障。客户端意图 SQLite 和独立收件箱 SQLite 分开保存；验收只信收件内容、版本、摘要、唯一性和客户端完成状态。`receipt_lost_crash` 在收件箱提交后用子进程 `SIGKILL`，再启动新进程恢复；其余超时是显式模拟，不能混为真实进程故障。D001 固定输入、判据和复跑入口见 [决策记录](decisions/001-report-receipt.md)。
