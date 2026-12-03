"""One stage of reports/agentic-rl on a GPU machine: a Kaggle kernel (T4 x2) or a rented box (e.g. 2 x RTX 4090).

On Kaggle, `scripts/rl/kaggle_push.sh` writes MODE and COMMIT below and pushes this file as a script kernel.
On a rented box, `scripts/rl/box.sh` runs it with environment variables instead (HB_MODE, HB_COMMIT, HB_WORK,
HB_TMP, HB_MODELS, HB_DTYPE, HB_SKIP_INSTALL). Progress goes to <work>/STATUS.md, results to <work>/out/*.json,
GPU utilisation every 10 s to <work>/out/gpu_<mode>.csv.

Modes:
  smoke       selfcheck, 24 expert shifts -> 6 SFT steps, base and SFT eval on 8 seeds, 10 GRPO steps (timings)
  smoke-grpo  the same without selfcheck and evals (both passed on Kaggle T4 in smoke run 2): SFT, then GRPO only
  sft    200 expert shifts -> SFT (2 epochs) -> merged model; base and SFT eval (40 seeds), offline next-action
         accuracy on held-out shifts, and the gate (PLAN.md)
  grpo   GRPO from the merged SFT model (100 steps), merged; SFT+GRPO eval and offline accuracy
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
MODE = os.environ.get("HB_MODE", MODE)
COMMIT = os.environ.get("HB_COMMIT", COMMIT)
REPO = "https://github.com/langju123456/horizon-bench"
BASE = os.environ.get("HB_BASE", "Qwen/Qwen3-1.7B")

W = Path(os.environ.get("HB_WORK", "/kaggle/working"))
OUT = W / "out"
TMP = Path(os.environ.get("HB_TMP", "/kaggle/tmp"))
MODELS = Path(os.environ.get("HB_MODELS", str(W / "models")))
CODE = TMP / "horizon-bench"
STATUS = W / "STATUS.md"
RESULT: dict = {"mode": MODE, "commit": COMMIT, "dtype": os.environ.get("HB_DTYPE", "fp16"), "steps": {}}
for d in (OUT, TMP, MODELS):
    d.mkdir(parents=True, exist_ok=True)


def note(msg: str) -> None:
    line = f"[{time.strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    with open(STATUS, "a") as fh:
        fh.write(line + "\n")


def save() -> None:
    (OUT / f"{MODE}.json").write_text(json.dumps(RESULT, indent=1, ensure_ascii=False))


def _record(name: str, code: int, t0: float) -> bool:
    RESULT["steps"][name] = {"ok": code == 0, "exit": code, "s": round(time.time() - t0, 1)}
    if code != 0:
        RESULT["steps"][name]["tail"] = (OUT / f"{name}.log").read_text(errors="replace")[-1500:]
    note(f"end {name}: exit {code} in {time.time() - t0:.0f}s")
    save()
    return code == 0


def _popen(name: str, cmd: str, env: dict | None) -> subprocess.Popen:
    note(f"start {name}: {cmd[:160]}")
    log = open(OUT / f"{name}.log", "w")  # noqa: SIM115 - closed with the process
    return subprocess.Popen(["bash", "-lc", cmd], stdout=log, stderr=subprocess.STDOUT,
                            env={**os.environ, **(env or {})}, cwd=str(CODE) if CODE.exists() else None)


def sh(name: str, cmd: str, env: dict | None = None, timeout: int = 4 * 3600) -> bool:
    """Run one step; its output goes to out/<name>.log; time and exit code go to RESULT."""
    t0 = time.time()
    p = _popen(name, cmd, env)
    try:
        code = p.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        p.kill()
        code = -9
    return _record(name, code, t0)


def sh_parallel(steps: list[tuple[str, str, dict]], timeout: int = 4 * 3600) -> dict[str, bool]:
    """Run steps at the same time (one per GPU)."""
    t0 = time.time()
    procs = [(name, _popen(name, cmd, env)) for name, cmd, env in steps]
    done = {}
    for name, p in procs:
        try:
            code = p.wait(timeout=max(1, timeout - (time.time() - t0)))
        except subprocess.TimeoutExpired:
            p.kill()
            code = -9
        done[name] = _record(name, code, t0)
    return done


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


# Share of GPU 0 vLLM may take. Smoke run 2 used 0.85 on a 16 GB T4 and the server ran out of memory receiving the
# first weight update (it allocates ~1 GiB packed receive buffers outside its own pool); the trainer then waited on
# the broadcast for 3 hours. 0.6 leaves room for the buffers.
# max_model_len: during GRPO, TRL asks for max_completion_length (4096) new tokens at every turn, on top of a context
# that already holds the 3.4k-token prompt and up to 4096 tokens of the episode so far. 8192 was refused at the
# fifth request of smoke-grpo run 1 (4344 + 4096 > 8192); 16384 covers prompt + 2 x 4096.
VLLM_MEM = os.environ.get("HB_VLLM_MEM", "0.6")


def with_vllm_server(model: Path, run: "callable") -> None:
    """Start `trl vllm-serve` on GPU 0, call run() (training on GPU 1), stop the server."""
    dtype = "bfloat16" if RESULT["dtype"] == "bf16" else "half"
    server = _popen("vllm_server", f"trl vllm-serve --model {model} --dtype {dtype} --gpu_memory_utilization "
                                   f"{VLLM_MEM} --max_model_len 16384 --enable_prefix_caching True", GPU0)
    up = wait_health("http://127.0.0.1:8000", 900)
    RESULT["vllm_server_up"] = up
    note(f"vllm server up: {up}")
    try:
        if up:
            run()
    finally:
        server.terminate()
        try:
            server.wait(timeout=60)
        except subprocess.TimeoutExpired:
            server.kill()


STATUS.write_text(f"# agentic-rl {MODE} at {COMMIT} ({RESULT['dtype']})\n")
t_start = time.time()
gpu_log = subprocess.Popen(
    f"nvidia-smi --query-gpu=timestamp,index,utilization.gpu,memory.used --format=csv -l 10 > {OUT}/gpu_{MODE}.csv",
    shell=True)

# ---- 1. code and environment -------------------------------------------------------------------------------------
if CODE.exists():
    ok = sh("clone", f"cd {CODE} && git fetch -q origin && git checkout -q {COMMIT} && git log --oneline -1")
else:
    ok = sh("clone", f"git clone -q {REPO} {CODE} && cd {CODE} && git checkout -q {COMMIT} && git log --oneline -1")
if os.environ.get("HB_SKIP_INSTALL") != "1":
    ok = ok and sh("install", " && ".join([
        "pip install -q 'vllm==0.31.0'",
        "pip install -q 'trl==1.19.0' 'peft>=0.18' 'transformers>=5.15,<5.18' 'datasets>=4.7'",
        "pip uninstall -y -q torchaudio torchao || true",
        f"pip install -q --no-deps -e {CODE}",
    ]), timeout=3600)
else:
    ok = ok and sh("install", f"pip install -q --no-deps -e {CODE}")
ENVCHECK = """
import json, torch, transformers, trl, peft, vllm
gpus = [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())]
print(json.dumps({"torch": torch.__version__, "transformers": transformers.__version__, "trl": trl.__version__,
                  "peft": peft.__version__, "vllm": vllm.__version__, "gpus": gpus}))
"""
ok = ok and sh("envcheck", f"python - <<'PY'\n{ENVCHECK}\nPY")
RESULT["env"] = last_json("envcheck") if ok else None
if ok:
    (TMP / "installed").touch()  # a rented box keeps its Python stack; box.sh skips the install next time
save()
if not ok:
    note("stopped: environment")
    gpu_log.terminate()
    sys.exit(0)

HB = f"python {CODE}/scripts/rl/hbrl.py"
GPU0, GPU1 = {"CUDA_VISIBLE_DEVICES": "0"}, {"CUDA_VISIBLE_DEVICES": "1"}
SFT_MODEL = Path(os.environ.get("HB_SFT_MODEL", str(MODELS / "sft")))

if MODE in ("smoke", "smoke-grpo"):
    FULL = MODE == "smoke"
    SFT_DATA, ADAPTER, MERGED = TMP / "smoke-sft.jsonl", TMP / "smoke-sft-adapter", TMP / "smoke-sft-merged"
    if FULL and sh("selfcheck", f"{HB} selfcheck --model {BASE} --n 3 --out {OUT}/selfcheck.json", GPU0):
        RESULT["selfcheck"] = json.loads((OUT / "selfcheck.json").read_text())
    if sh("build_sft", f"{HB} build-sft --model {BASE} --first 0 --n 24 --out {SFT_DATA}", GPU0):
        RESULT["sft_data"] = last_json("build_sft")
    if sh("sft", f"{HB} sft --model {BASE} --data {SFT_DATA} --out {ADAPTER} --max-steps 6 --accum 4", GPU0):
        RESULT["sft"] = last_json("sft")
        sh("merge", f"{HB} merge --model {BASE} --adapter {ADAPTER} --out {MERGED}", GPU0)
    evals = [("eval_base", f"{HB} eval --model {BASE} --arm base --n 8 --out {OUT}/smoke_eval_base.json", GPU0)]
    if MERGED.exists():
        evals.append(("eval_sft", f"{HB} eval --model {MERGED} --arm sft-smoke --n 8 "
                                   f"--out {OUT}/smoke_eval_sft.json", GPU1))
    for name, ok_ in (sh_parallel(evals) if FULL else {}).items():
        RESULT[name] = last_json(name) if ok_ else None
    if MERGED.exists():
        def smoke_grpo() -> None:
            env = {**GPU1, "HB_RL_EPISODE_LOG": str(OUT / "smoke_grpo_episodes.jsonl")}
            cmd = f"{HB} grpo --model {MERGED} --out {TMP}/smoke-grpo --steps 10 --save-every 1000"
            if sh("grpo", cmd, env, timeout=75 * 60):  # 10 steps; a hang must not eat the session
                RESULT["grpo"] = last_json("grpo")
            for f in ("log_history.json", "ledger.json"):
                if (TMP / "smoke-grpo" / f).exists():
                    shutil.copy(TMP / "smoke-grpo" / f, OUT / f"smoke_grpo_{f}")
        with_vllm_server(MERGED, smoke_grpo)

elif MODE == "sft":
    SFT_DATA, ADAPTER = TMP / "sft.jsonl", MODELS / "sft-adapter"
    if sh("build_sft", f"{HB} build-sft --model {BASE} --first 0 --n 200 --out {SFT_DATA}", GPU0):
        RESULT["sft_data"] = last_json("build_sft")
    if sh("sft", f"{HB} sft --model {BASE} --data {SFT_DATA} --out {ADAPTER} --epochs 2 --accum 4", GPU0):
        RESULT["sft"] = last_json("sft")
        shutil.copy(ADAPTER / "train_log.json", OUT / "sft_train_log.json")
        sh("merge", f"{HB} merge --model {BASE} --adapter {ADAPTER} --out {SFT_MODEL}", GPU0)
    evals = [("eval_base", f"{HB} eval --model {BASE} --arm base --out {OUT}/eval_base.json", GPU0)]
    if SFT_MODEL.exists():
        evals.append(("eval_sft", f"{HB} eval --model {SFT_MODEL} --arm sft --out {OUT}/eval_sft.json", GPU1))
    for name, ok_ in sh_parallel(evals).items():
        RESULT[name] = last_json(name) if ok_ else None
    offl = [("offline_base", f"{HB} offline --model {BASE} --arm base --out {OUT}/offline_base.json", GPU0)]
    if SFT_MODEL.exists():
        offl.append(("offline_sft", f"{HB} offline --model {SFT_MODEL} --arm sft --out {OUT}/offline_sft.json",
                     GPU1))
    for name, ok_ in sh_parallel(offl).items():
        RESULT[name] = last_json(name) if ok_ else None
    other = ((RESULT.get("offline_sft") or {}).get("cells") or {}).get("other") or {}
    RESULT["gate"] = {"other_name_acc": other.get("name_acc"), "threshold": 0.5,
                      "passed": (other.get("name_acc") or 0) >= 0.5}
    note(f"gate: {RESULT['gate']}")

elif MODE == "grpo":
    if not SFT_MODEL.exists():
        note(f"stopped: no SFT model at {SFT_MODEL}")
    else:
        ADAPTER, GRPO_MODEL = MODELS / "grpo-adapter", MODELS / "grpo"
        steps = int(os.environ.get("HB_GRPO_STEPS", "100"))

        def full_grpo() -> None:
            env = {**GPU1, "HB_RL_EPISODE_LOG": str(OUT / "grpo_episodes.jsonl")}
            if sh("grpo", f"{HB} grpo --model {SFT_MODEL} --out {ADAPTER} --steps {steps} --save-every 25", env,
                  timeout=10 * 3600):
                RESULT["grpo"] = last_json("grpo")
            for f in ("log_history.json", "ledger.json"):
                if (ADAPTER / f).exists():
                    shutil.copy(ADAPTER / f, OUT / f"grpo_{f}")
        with_vllm_server(SFT_MODEL, full_grpo)
        if (ADAPTER / "adapter_config.json").exists():
            sh("merge", f"{HB} merge --model {SFT_MODEL} --adapter {ADAPTER} --out {GRPO_MODEL}", GPU0)
        if GRPO_MODEL.exists():
            res = sh_parallel([
                ("eval_grpo", f"{HB} eval --model {GRPO_MODEL} --arm sft+grpo --out {OUT}/eval_grpo.json", GPU0),
                ("offline_grpo", f"{HB} offline --model {GRPO_MODEL} --arm sft+grpo "
                                 f"--out {OUT}/offline_grpo.json", GPU1)])
            for name, ok_ in res.items():
                RESULT[name] = last_json(name) if ok_ else None

gpu_log.terminate()
RESULT["wall_s"] = round(time.time() - t_start, 1)
save()
note(f"done in {RESULT['wall_s']:.0f}s")
