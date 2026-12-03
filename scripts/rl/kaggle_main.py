"""Kaggle kernel entry for reports/agentic-rl (GPU T4 x2, Internet on).

`scripts/rl/kaggle_push.sh` writes MODE and COMMIT below and pushes this file as a script kernel.
Progress goes to /kaggle/working/STATUS.md; results to /kaggle/working/out/*.json. Models stay in /kaggle/tmp
except the ones a later kernel needs.

Modes:
  smoke  install, selfcheck, 24 expert shifts -> 6 SFT steps, base and SFT eval on 8 seeds, 10 GRPO steps
"""

import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

MODE = "smoke"
COMMIT = "main"
REPO = "https://github.com/langju123456/horizon-bench"
BASE = "Qwen/Qwen3-1.7B"

W = Path("/kaggle/working")
OUT = W / "out"
TMP = Path("/kaggle/tmp")
CODE = TMP / "horizon-bench"
STATUS = W / "STATUS.md"
RESULT: dict = {"mode": MODE, "commit": COMMIT, "steps": {}}
for d in (OUT, TMP):
    d.mkdir(parents=True, exist_ok=True)


def note(msg: str) -> None:
    line = f"[{time.strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    with open(STATUS, "a") as fh:
        fh.write(line + "\n")


def save() -> None:
    (OUT / f"{MODE}.json").write_text(json.dumps(RESULT, indent=1, ensure_ascii=False))


def sh(name: str, cmd: str, env: dict | None = None, timeout: int = 3 * 3600) -> bool:
    """Run one step; its output goes to out/<name>.log; time and exit code go to RESULT."""
    t0 = time.time()
    note(f"start {name}: {cmd[:160]}")
    with open(OUT / f"{name}.log", "w") as log:
        try:
            p = subprocess.run(["bash", "-lc", cmd], stdout=log, stderr=subprocess.STDOUT, timeout=timeout,
                               env={**os.environ, **(env or {})}, cwd=str(CODE) if CODE.exists() else None)
            code = p.returncode
        except subprocess.TimeoutExpired:
            code = -9
    tail = (OUT / f"{name}.log").read_text(errors="replace")[-1500:]
    RESULT["steps"][name] = {"ok": code == 0, "exit": code, "s": round(time.time() - t0, 1)}
    if code != 0:
        RESULT["steps"][name]["tail"] = tail
    note(f"end {name}: exit {code} in {time.time() - t0:.0f}s")
    save()
    return code == 0


def last_json(name: str) -> dict | None:
    for line in reversed((OUT / f"{name}.log").read_text(errors="replace").splitlines()):
        if line.startswith("{"):
            try:
                return json.loads(line)
            except json.JSONDecodeError:
                continue
    return None


def wait_health(url: str, seconds: int) -> bool:
    end = time.time() + seconds
    while time.time() < end:
        try:
            with urllib.request.urlopen(url + "/health/", timeout=5) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(10)
    return False


STATUS.write_text(f"# agentic-rl {MODE} at {COMMIT}\n")
t_start = time.time()

# ---- 1. code and environment -------------------------------------------------------------------------------------
ok = sh("clone", f"git clone -q {REPO} {CODE} && cd {CODE} && git checkout -q {COMMIT} && git log --oneline -1")
ok = ok and sh("install", " && ".join([
    "pip install -q 'vllm==0.31.0'",
    "pip install -q 'trl==1.19.0' 'peft>=0.18' 'transformers>=5.15,<5.18' 'datasets>=4.7'",
    "pip uninstall -y -q torchaudio torchao || true",
    f"pip install -q --no-deps -e {CODE}",
]), timeout=3600)
ENVCHECK = """
import json, torch, transformers, trl, peft, vllm
gpus = [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())]
print(json.dumps({"torch": torch.__version__, "transformers": transformers.__version__, "trl": trl.__version__,
                  "peft": peft.__version__, "vllm": vllm.__version__, "gpus": gpus}))
"""
ok = ok and sh("envcheck", f"python - <<'PY'\n{ENVCHECK}\nPY")
RESULT["env"] = last_json("envcheck") if ok else None
save()
if not ok:
    note("stopped: environment")
    sys.exit(0)

HB = f"python {CODE}/scripts/rl/hbrl.py"
GPU0, GPU1 = {"CUDA_VISIBLE_DEVICES": "0"}, {"CUDA_VISIBLE_DEVICES": "1"}

if MODE == "smoke":
    SFT_DATA, ADAPTER, MERGED = TMP / "sft.jsonl", TMP / "sft-adapter", TMP / "sft-merged"
    if sh("selfcheck", f"{HB} selfcheck --model {BASE} --n 3 --out {OUT}/selfcheck.json", GPU0):
        RESULT["selfcheck"] = json.loads((OUT / "selfcheck.json").read_text())
    if sh("build_sft", f"{HB} build-sft --model {BASE} --first 0 --n 24 --out {SFT_DATA}", GPU0):
        RESULT["sft_data"] = last_json("build_sft")
    if sh("sft", f"{HB} sft --model {BASE} --data {SFT_DATA} --out {ADAPTER} --max-steps 6 --accum 4", GPU0):
        RESULT["sft"] = last_json("sft")
        sh("merge", f"{HB} merge --model {BASE} --adapter {ADAPTER} --out {MERGED}", GPU0)
    if sh("eval_base", f"{HB} eval --model {BASE} --arm base --n 8 --out {OUT}/eval_base.json", GPU0):
        RESULT["eval_base"] = last_json("eval_base")
    if MERGED.exists() and sh("eval_sft", f"{HB} eval --model {MERGED} --arm sft-smoke --n 8 "
                                          f"--out {OUT}/eval_sft.json", GPU0):
        RESULT["eval_sft"] = last_json("eval_sft")
    if MERGED.exists():
        server_log = open(OUT / "vllm_server.log", "w")  # noqa: SIM115 - the server outlives this block
        server = subprocess.Popen(
            ["bash", "-lc", f"trl vllm-serve --model {MERGED} --dtype half --gpu_memory_utilization 0.85 "
                            "--max_model_len 8192 --enable_prefix_caching True"],
            stdout=server_log, stderr=subprocess.STDOUT, env={**os.environ, **GPU0})
        up = wait_health("http://127.0.0.1:8000", 900)
        RESULT["vllm_server_up"] = up
        note(f"vllm server up: {up}")
        if up:
            env = {**GPU1, "HB_RL_EPISODE_LOG": str(OUT / "grpo_episodes.jsonl")}
            cmd = f"{HB} grpo --model {MERGED} --out {TMP}/grpo --steps 10 --save-every 1000"
            if sh("grpo", cmd, env, timeout=3 * 3600):
                RESULT["grpo"] = last_json("grpo")
            hist = TMP / "grpo" / "log_history.json"
            if hist.exists():
                shutil.copy(hist, OUT / "grpo_log_history.json")
        server.terminate()
        try:
            server.wait(timeout=60)
        except subprocess.TimeoutExpired:
            server.kill()

RESULT["wall_s"] = round(time.time() - t_start, 1)
save()
note(f"done in {RESULT['wall_s']:.0f}s")
