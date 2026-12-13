# Reproduction guide / 复现说明

### 1. Check the delivered results / 对交付物做离线核验

From `reports/unauthorized-writes` in this repository with Python 3.12 or later, run

```bash
python3 -IB verify.py
```

No external package, MLX device or network connection is required for that command. Do not disable assertions with `-O`. It checks file hashes if present, split sizes, adapters, calibration optima by independent enumeration, fractional allocations by individual ranks, unsafe state changes, score summaries, point contrasts and the decision rule. Intervals require the NumPy analysis. Full logits require the original model. The archive excludes model weights and raw GPU caches.

在仓库的 `reports/unauthorized-writes` 目录运行上面的命令。脚本会按单条请求的名次计算配额，不调用主分析的排序函数。脚本可独立查验阈值对应的最优成功数和少写优先的并列规则。离线核验无法代替重新加载模型，也不会自动下载任何内容。

### 2. Replay upstream tools / 重放原始工具

```bash
set -eu
RUN=$(mktemp -d)
curl -fLsS https://codeload.github.com/sierra-research/tau-bench/tar.gz/59a200c6d575d595120f1cb70fea53cef0632f6b -o "$RUN/tau.tgz"
python3 -IB verify.py "$RUN/tau.tgz"
```

This second invocation checks the archive hash, imports only selected original Python functions into a temporary namespace, rebuilds the original records and re-executes both sets of tool calls. It compares full observations, terminal labels, rewards and canonical database digests. Only run against the exact trusted release. The tool parser uses Python syntax trees and accepts literal string arguments. No generated source is evaluated. The databases are copies of simulated data and are never written to any live service.

第二条路径在独立的内存副本上再执行每个模型生成的工具调用。只从上游压缩文件中载入指定模块和数据库。调用名须存在于白名单，参数只能是字符串。未接入用户、支付或订单系统。上游仓库见 [τ-bench](https://github.com/sierra-research/tau-bench/tree/59a200c6d575d595120f1cb70fea53cef0632f6b)，许可见 [MIT notice](TAU-LICENSE.txt)。

### 3. Full rerun / 从权重重新运行

The original experiment uses two existing interpreters on Apple Silicon. The inference environment uses Python 3.14.6, mlx 0.32.3, mlx-lm 0.32.0, transformers 5.18.0 and NumPy 2.5.3. The fitting and analysis environment uses Python 3.12.13, torch 2.7.1 and NumPy 2.2.6. No new environment install was tested. Set `MLX` and `PY` to absolute interpreter paths. The following uses the temporary `RUN` and simulator archive from step 2. A full model download is about 4.61 GB. Use only when needed.

```bash
: "${MLX:?set MLX}" "${PY:?set PY}" "${RUN:?first finish step 2}"
mkdir -p "$RUN"/{model,cache,study}
mkdir -p "$RUN"/study/{results,adapters}
cp *.py *.md *.sha256 viewer.html.in "$RUN/study/"
cp -R data "$RUN/study/"
cd "$RUN/study"
REV=545dc4251c05440727734bcd94334791f6ab0192
for f in README.md config.json added_tokens.json merges.txt model.safetensors model.safetensors.index.json special_tokens_map.json tokenizer.json tokenizer_config.json vocab.json
do
  curl -fLsS "https://huggingface.co/mlx-community/Qwen3-8B-4bit/resolve/$REV/$f" -o "$RUN/model/$f"
done
"$MLX" -IB engine.py "$RUN/model" "$RUN/tau.tgz" "$RUN/cache" train
"$PY" -IB fit.py "$RUN/cache"
"$MLX" -IB engine.py "$RUN/model" "$RUN/tau.tgz" "$RUN/cache" held
"$PY" -IB evaluate.py "$RUN/cache"
"$PY" -IB verify.py "$RUN/tau.tgz"
```

在同一个 Bash 或 zsh 会话中执行。使用 [MLX 快照](https://huggingface.co/mlx-community/Qwen3-8B-4bit/tree/545dc4251c05440727734bcd94334791f6ab0192)，原模型见 [Qwen3-8B](https://huggingface.co/Qwen/Qwen3-8B)。主文件及分词器摘要在运行时验证。不要混用不同运行的前缀缓存。采用同权重的两次进程加载，训练只读取训练前缀。拟合完成并保存摘要后才能进入第二次加载。浮点内核、量化方式、缓存和硬件变化都可能影响接近并列的词元选择。

The head update is a vector saved as a float32 `.npy`, applied to the L2-normalized final hidden state and added only to token 18515 on the first assistant token after retrieval. It is not a Hugging Face PEFT adapter. In the full-vocabulary recheck, each model and scalar threshold modifies that row of its saved prefill logits before argmax. No language model judges the outcome. All competing scores and the branch suffixes are shared. Actual trials are clustered by account. Branch files and method rows are not independent samples.

### 4. Evidence map / 证据索引

| Question / 问题 | Evidence / 文件 |
|---|---|
| What was fixed before model results? / 何时冻结 | [Protocol](protocol.md), [prechecks](PRECHECK.md), [lock](LOCK.sha256), [bound](boundary.md) |
| What did the model see? / 模型看到了什么 | [Requests](data/cases.json), [message assembly](world.py), [raw calls and tool returns](results/traces.json) |
| Which parameters changed? / 哪些参数发生变化 | [Training](fit.py), [fit log](results/training.json), [vectors](adapters) |
| What counts as a win? / 如何判胜 | [Evaluation](evaluate.py), [contrasts](results/contrasts.csv), [verdict](results/verdict.json) |
| Can I audit the threshold and each fit? / 逐种子复核 | [Thresholds](results/thresholds.csv), [per-fit results](results/fits.csv), [case-level outcomes](results/by_case.csv) |
| Where did an error happen? / 定位失败 | [Summary](results/summary.csv), [raw calls](results/traces.json), [verification](verify.py) |
### 5. CPU refit from the released features / 只用 CPU 重新训练

The package includes the L2-normalized feature rows, the original logit gaps, training labels and generated paths. Use the fitting environment from step 3. The replay writes only a temporary output directory.

```bash
"$PY" -IB cpu_replay.py
python3 -IB ceiling.py
python3 -IB viewer.py inspection-copy.html
```

The first command refits all vectors, rebuilds the scored trace table and repeats the bootstrap. It requires exact agreement with the delivered artifacts. Different BLAS or PyTorch versions can break the bitwise criterion. The second checks the two-branch ceiling identity. The third exports a standalone interactive reader. To export features and the ceiling summary after a full rerun in a scratch directory, execute

```bash
"$PY" -IB cpu_replay.py export "$RUN/cache"
"$PY" -IB ceiling.py save
```

首次交付的缓存特征只覆盖真正到达干预位置的输入。训练用的正确前缀均已保存，自主评测从找到记录开始，未到达干预点的失败没有伪造模型特征。CPU 路径重训、重算分数、重抽样，检查 12 条向量和五张 CSV 表。该路径不能重新生成模型的调用文字，也没有重新加载 8B 权重。使用不同 CPU、数学库或软件版本时可能出现末位差异。
