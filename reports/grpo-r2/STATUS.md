# 第二轮状态（2026-12-05 09:30 北京时间）

## 做到哪
- 本地克隆 `~/code/horizon-bench-r2`，推送地址已设为无效值，只在本地提交。
- 登记文件 [REGISTRATION.md](REGISTRATION.md) 已在任何第二轮 GPU 任务之前提交（9c63a46）。
- 第二轮监视进程 `com.langju.horizon-bench.grpo-r2` 已启动，目录 `~/.horizon-bench/kaggle/r2-dec05/`。顺序：等第一轮 7 个任务全部 COMPLETE → 摸底 small、easy（开发种子 5000–5063）→ 摸底结果写进登记并提交 → small 提升空间 ≥ 15 个百分点才训练 GRPO 20 步 → 中点检查 → 6 个评测分片 → 生成 `report.md`（两轮对比和分轮的简历候选句）并本地提交。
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
