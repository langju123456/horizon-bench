# 第二轮执行日志归档

> 第二轮已完成。最新结果见[两轮报告与复算方法](report.md)，原始记录见[训练与评测分片](raw/)。
> 下文保留 12 月 5 日当时的排队、额度和分片调整记录。所列时间和任务状态均为历史快照。

## 第二轮状态（2026-12-05 09:30 北京时间）

## 做到哪
- 本地克隆 `~/code/horizon-bench-r2`，推送地址已设为无效值，只在本地提交。
- 登记文件 [REGISTRATION.md](REGISTRATION.md) 已在任何第二轮 GPU 任务之前提交（9c63a46）。
- 第二轮监视进程 `com.langju.horizon-bench.grpo-r2` 已启动，目录 `~/.horizon-bench/kaggle/r2-dec05/`。顺序：等第一轮 7 个任务全部 COMPLETE → 摸底 small、easy（开发种子 5000–5063）→ 摸底结果写进登记并提交 → small 提升空间 ≥ 15 个百分点才训练 GRPO 20 步 → 中点检查 → 6 个评测分片 → 生成 `report.md`（两轮对比）并本地提交。
- 摸底、训练、评测都还没有跑，第二轮目前没有任何实验数字。
- 提交脚本做过一次干跑（不推送），生成的内核带 `HB_RL_STAGE=small`。`report_r2.py` 没有试跑过。

## Kaggle 额度（`kaggle quota`）
- 开工时：已用 0.05h / 30h，剩 29.95h；下次刷新 2026-12-12 00:00 UTC（北京时间 08:00）。本周自限 20h，两轮合计。
- 估算（非实测）：第一轮本周约 7h，第二轮约 12h，合计接近 20h。提交前要求余额不小于任务超时，所以最后 1–2 个评测分片很可能等到 **2026-12-12 08:00（北京时间）** 之后。监视进程会自己等。
- 时间估计：第一轮约在 12-05 下午跑完；第二轮若不卡额度，约在 12-06 凌晨完成。

## watch.py 的改动（第一轮目录）
- Kaggle 的 `quota_view`、`kernels_list`、`kernels_output` 改走 SDK 自带的 `KaggleApi.with_retry`（指数退避，12 次，累计约 7 分钟；只重试连接/SSL 错误和 429）。`kernels_status` 原来就有重试，未改。
- 提交子进程只在输出含网络错误时重试，最多 5 次，间隔 1、2、4、8 分钟；重试前先查任务是否已经到了 Kaggle。这段是自写的，SDK 的重试包不到子进程。
- HTTP 5xx 不在 SDK 的重试范围内，仍会让进程退出。
- 正在跑的第一轮进程（PID 47220）没有重启，下次启动才生效。
- 差异和改前副本：`~/.horizon-bench/kaggle/r2-dec05/watch-retry.diff`、`watch.py.before-retry`；离线测试 `test_retry.py` 通过。

## 自写代码（开源优先）
- 重试用 SDK 内置功能。`watch_r2.py` 由第一轮 `watch.py` 复制改参数，`report_r2.py` 调用现有的 `compare_grpo.py`。这两个胶水脚本没有另找外部开源编排工具。

## 数字与出处
- 脚本专家 dev 5000–5063 轨迹字符数中位数：tiny 7,918，small 9,889，easy 21,206（`census.py`）。
- 第一轮 SFT 在 tiny dev 5000–5031：79/84，平均补全 2,435 token（`formal-dec04/hb-formal-dev10-dec04/out/eval_sft.json`）。
- small 索引 40–599 初始工单 1,667 张（`power.py`），所需种子 482，用 560。

## 卡在哪
- 等第一轮跑完。第一轮若有任务失败，第二轮会一直等，不会占 GPU。
- easy 按现协议的 4096 token 上限估计做不完（估计约 6,500），已登记为只记录不训练。

## 需要用户决定
- 现在不需要操作。Mac 要保持开机、不重启（重启后两个监视进程都要手动再加载）。
- 若想用 easy，需要放宽 token 上限，等于换评测协议，要另行登记。
- 若 small 的 SFT 合规完成率高于 85%，监视进程会停下，届时再定。
- 停掉第二轮：`launchctl bootout gui/$(id -u)/com.langju.horizon-bench.grpo-r2`（已提交的 Kaggle 任务会继续跑完）。

## 更新（12-05 下午）：评测分片与周上限

以下内容替代上文中「周自限 20h」「6 个评测分片」「等 7 个任务」和「`report_r2.py` 没有试跑过」几处。

### 跑之前的检查
1. 先例：超时取消的状态记录见 <https://github.com/TranBaDat2607/claude-code-kaggle-grandmaster/issues/55>（第三方记录，非官方说明）。内核长时间 QUEUED 的原因，搜索没有找到同类记录（只有一则无结论的旧帖 <https://forums.fast.ai/t/kaggle-kernel-stuck-draft-in-queued/60508>）。small 场景 80 种子分片的耗时没有先例，以下按第一轮 tiny 推算，是假设。
2. 起点、官方默认、硬件：不涉及训练和协议改动，沿用登记。
3. 资源：Kaggle 已用 2.55h / 30h。未用 Modal、API、Mac GPU。
4. 小步实测：还没有；第一个 small 分片提交后才有实际耗时。
5. 失败处理：分片超时则监视进程报错停下，按实测耗时缩小分片（切点保持 40 的倍数）；额度不足则等待刷新；汇总缺分片会直接报错，不耗 GPU。

### 改动
- `watch_r2.py`：base-sft 分片改为 80/80/40，grpo 仍为 200；超时仍按原公式（第一轮最慢分片的 2 倍，限 5400–10800 秒）；等待的第一轮任务名换成续跑后的 13 个；周上限 28h。
- `scripts/rl/formal_kaggle.py`：提交脚本里另有一处 20h 上限，同步改为 28h。
- `report_r2.py`：按分片清单读取并校验提交号、种子范围和条数。第二轮没有单独的 collect 脚本，汇总由它完成。
- 改前副本：`~/.horizon-bench/kaggle/r2-dec05/*.before-shard`。
- 假数据试跑通过（12 个分片，三个臂各覆盖种子索引 0–599，缺一个文件时报错）；base-sft 分片做过一次不推送的提交干跑。

### 第一轮排队的内核
`hb-formal-eval-base-sft-0n80-dec05` 北京时间 13:03 提交，14:30 仍为 QUEUED。账户内 12-03 以来的内核没有处于 RUNNING 的，配额接口的预留时长为 0。原因不明。网页上打开的交互式会话不在内核列表里，这一点没有核实。没有取消任何内核。
