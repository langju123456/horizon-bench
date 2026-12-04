# agentic-rl smoke-grpo at c4967f2498315ba25a48895e16e37fc3127445b5 (fp16)
[18:46:47] start clone: git clone -q https://github.com/langju123456/horizon-bench /kaggle/tmp/horizon-bench && cd /kaggle/tmp/horizon-bench && git checkout -q c4967f2498315ba25a48895e
[18:46:49] end clone: exit 0 in 2s
[18:46:49] start install: pip install -q 'vllm==0.31.0' && pip install -q 'trl==1.19.0' 'peft>=0.18' 'transformers>=5.15,<5.18' 'datasets>=4.7' && pip uninstall -y -q torchaudio torchao 
[18:50:29] end install: exit 0 in 220s
[18:50:29] start envcheck: python - <<'PY'

import json, torch, transformers, trl, peft, vllm
gpus = [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())]
print(json.d
[18:50:57] end envcheck: exit 0 in 28s
[18:50:57] start build_sft: python /kaggle/tmp/horizon-bench/scripts/rl/hbrl.py build-sft --model Qwen/Qwen3-1.7B --first 0 --n 24 --out /kaggle/tmp/smoke-sft.jsonl
[18:51:15] end build_sft: exit 0 in 18s
[18:51:15] start sft: python /kaggle/tmp/horizon-bench/scripts/rl/hbrl.py sft --model Qwen/Qwen3-1.7B --data /kaggle/tmp/smoke-sft.jsonl --out /kaggle/tmp/smoke-sft-adapter --max-ste
[18:54:39] end sft: exit 0 in 204s
[18:54:39] start merge: python /kaggle/tmp/horizon-bench/scripts/rl/hbrl.py merge --model Qwen/Qwen3-1.7B --adapter /kaggle/tmp/smoke-sft-adapter --out /kaggle/tmp/smoke-sft-merged
[18:55:20] end merge: exit 0 in 41s
[18:55:20] start vllm_server: trl vllm-serve --model /kaggle/tmp/smoke-sft-merged --dtype half --gpu_memory_utilization 0.6 --max_model_len 16384 --enable_prefix_caching True
[18:57:50] vllm server up: True
[18:57:50] start grpo: python /kaggle/tmp/horizon-bench/scripts/rl/hbrl.py grpo --model /kaggle/tmp/smoke-sft-merged --out /kaggle/tmp/smoke-grpo --steps 10 --save-every 1000
[20:12:50] end grpo: exit -9 in 4500s
[20:12:51] done in 5165s
