# 多轮工具调用训练实证 · Qwen3-1.7B 的两轮 GRPO 对照

**把任务调难后，组内奖励更容易拉开差距。两轮实验均未检出 GRPO 相对 SFT 的可靠增益。**
每轮以同一份 SFT 权重为起点，在双 T4 上训练 20 步。每步采样两个租赁班次，每班八条轨迹。
两轮共 **640 个训练回合**。下表仅统计新增的留出集，共 **3,360 个评测回合**（2 个场景 × 3 组模型 × 560 个班次）。

[训练架构](../../README.md) · [首轮报告](../grpo/report.md) · [第二轮登记](REGISTRATION.md) · [复算步骤](#复算两轮结果) · [代码版本对照](../grpo-commit-map.md)

## 训练效果

|轮次（场景）|base|SFT|SFT+GRPO|GRPO − SFT（百分点，95% 区间）|
|---|---:|---:|---:|---|
|第一轮（tiny：2 张工单、16 步）|0/1102（0.0%）|1401/1481（94.6%）|1401/1484（94.4%）|-0.2（-0.7 至 +0.2）|
|第二轮（small：3 张工单、20 步）|1/1668（0.1%）|1056/2013（52.5%）|1059/1997（53.0%）|+0.6（-0.9 至 +2.0）|

合规完成率等于全部合规完成的工单数除以实际到达的工单数。一次正确的空房答复会引出新的预约请求，因此同一批种子下各组的工单总数可以不同。每轮都在同一组种子内比较模型，差值先用未取整的比例计算，再显示到小数点后一位。

区间由 10,000 次按班次种子配对的 Bootstrap 得出。每个场景只做了一次 GRPO 训练，区间只描述评测班次的抽样波动。两个场景各有自己的任务难度，表中跨行差值不能用来估计训练收益。

## 为什么做第二轮

首轮 SFT 在留出集上已经达到 94.6%，距满分仅 5.4 个百分点，无法达到原定的 15 个百分点提升目标。
第二轮以开发集挑选场景。SFT 在 small 上合规完成 115/220 张工单，64 个班次中 7 个触及生成上限。
根据[预先登记的规则](REGISTRATION.md)，保留原 SFT 权重和训练配置，改为每班 3 张初始工单、20 个环境步。

## 模型在同一班次内能否得到不同反馈

GRPO 利用同组样本之间的相对奖励。若八条轨迹的奖励相同，组内比较就无法区分这八个行为序列。
我们在实验后按训练种子分组，把最大奖励与最小奖励之差小于 `1e-6` 记作近零。这个诊断独立于预先登记的主指标。

| 场景 | 组内奖励极差近零 | 采样与评分 | 四段训练计时 | 占比 |
|---|---:|---:|---:|---:|
| tiny | 18/40 | 3,572.5 秒 | 6,660.0 秒 | 53.6% |
| small | 5/40 | 5,204.8 秒 | 9,263.0 秒 | 56.2% |

第二轮有更多班次出现不同奖励。这个变化本身无法证明策略变好。训练计时来自 [GRPOTrainer 扩展](../../scripts/rl/hbrl.py) 记录的四份 ledger。采样与评分包括生成、执行工具、计算奖励，剩余时间还包括参数更新与权重同步。这里没有测量 GPU 空闲率或异步化加速比。

## 复算两轮结果

在 `grpo-formal-dec04` 分支的仓库根目录执行。使用 Python 3.11 以上版本，安装项目依赖后可以离线复算，无需 GPU、模型权重或 API 密钥。

```bash
python -m pip install -e .
python - <<'PY'
from collections import defaultdict
from pathlib import Path
import json
from scripts.rl.compare_grpo import compare

def read(path):
    return json.loads(path.read_text())

for stage, folder in [("tiny", "grpo"), ("small", "grpo-r2")]:
    root = Path("reports") / folder
    raw = root / "raw"
    files = sorted(raw.glob("hb-*-eval-*/eval_*.json"))
    if stage == "tiny":
        # Keep the completed SFT arm from the interrupted session for [0, 200).
        files = [p for p in files if p.name != "eval_sft.json" or read(p)["seeds"][0] >= 200]
        files += list(raw.glob("cancelled-*/eval_sft.json"))
    result = compare(files, first=40, n=560, stage=stage)
    saved = read(root / "comparison.json")["confirmatory_560"]
    assert result == saved, stage

    paths = sorted(raw.glob("*/ledger.json"))
    runs = [read(p) for p in paths]
    assert [b["step"] for r in runs for b in r["batches"]] == list(range(20))
    groups = defaultdict(list)
    for path in paths:
        lines = path.with_name("grpo_episodes.jsonl").read_text().splitlines()
        for line in lines:
            episode = json.loads(line)
            groups[episode["seed"]].append(episode["reward"])
    assert len(groups) == 40 and all(len(g) == 8 for g in groups.values())
    flat = sum(max(g) - min(g) < 1e-6 for g in groups.values())
    rollout = sum(r["rollout_s"] for r in runs)
    wall = sum(r["wall_s"] for r in runs)
    delta = result["comparisons"]["sft+grpo minus sft"]["difference"]
    print(f"{stage}  delta={100*delta:+.2f} pp  flat={flat}/40  rollout={rollout:.1f}/{wall:.1f}s")
PY
```

预期输出

```text
tiny  delta=-0.19 pp  flat=18/40  rollout=3572.5/6660.0s
small  delta=+0.57 pp  flat=5/40  rollout=5204.8/9263.0s
```

[对照程序](../../scripts/rl/compare_grpo.py)会拒绝重复或缺失的种子，逐条核验工具调用和工单判决。首轮有一次评测在 Base 阶段超时，SFT 的前 200 个班次已经完整写盘。上面的代码沿用该份记录，把重新分片得到的重复 SFT 结果留作复现检查。两次运行中 198/200 个班次的动作序列一致，200/200 个班次的合规工单数一致。

| 证据 | tiny | small |
|---|---|---|
| 训练与评测记录 | [原始分片](../grpo/raw/) | [原始分片](raw/) |
| 统计与区间 | [逐组结果](../grpo/comparison.json) | [逐组结果](comparison.json) |
| 实验设计 | [首轮计划](../agentic-rl/PLAN.md) | [第二轮登记](REGISTRATION.md) |
