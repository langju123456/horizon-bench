"""Submit one bounded, private Kaggle stage with the authenticated Kaggle CLI interpreter.

Run from the repository root. Read model artifacts directly from the preceding kernels.
Each slug denotes exactly one submitted run; use a new slug for a documented retry.
"""
import argparse
import json
import subprocess
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from kaggle.api.kaggle_api_extended import KaggleApi


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("slug")
    ap.add_argument("mode", choices=("formal-grpo", "formal-mid", "formal-eval"))
    ap.add_argument("--source", action="append", required=True)
    ap.add_argument("--boundary", type=int, default=0)
    ap.add_argument("--target", type=int, default=20)
    ap.add_argument("--arms", default="sft,grpo")
    ap.add_argument("--first", type=int, default=0)
    ap.add_argument("--count", type=int, default=40)
    ap.add_argument("--timeout", required=True, type=int)
    ap.add_argument("--commit", required=True)
    a = ap.parse_args()
    if a.mode == "formal-grpo":
        if a.boundary not in range(5, a.target + 1, 5) or len(a.source) != 1 + int(a.boundary > 5):
            ap.error("train in five-step segments; attach SFT and, after step five, one previous segment")
    else:
        arms = a.arms.split(",")
        if len(arms) not in (1, 2) or len(set(arms)) != len(arms) or set(arms) - {"base", "sft", "grpo"}:
            ap.error("expected one or two unique arms")
        if a.count <= 0 or a.first < 0 or len(a.source) != 1 + int("grpo" in arms):
            ap.error("invalid seed range or number of attached outputs")
        if "grpo" in arms and not 0 < a.boundary <= a.target:
            ap.error("specify the GRPO checkpoint boundary")
    k = KaggleApi()
    k.authenticate()
    q = k.quota_view()
    g = q.gpu_quota
    now = datetime.now(UTC)
    used, reserved = g.time_used.total_seconds(), g.time_reserved.total_seconds()
    remaining = min(20 * 3600, g.total_time_allowed.total_seconds()) - used - reserved
    if not 0 < a.timeout <= remaining - 120 or g.is_pay_to_scale_enabled or reserved:
        raise SystemExit(f"budget gate: {used=} {reserved=} {remaining=} timeout={a.timeout}")
    if not a.source or len(a.source) != len(set(a.source)):
        raise ValueError("expected distinct kernel sources")
    for slug in a.source:
        status = k.kernels_status("billina/" + slug).status.name
        if status != "COMPLETE":
            raise ValueError(f"{slug} is {status}")
    # Check the user's own listing: a successful job must never be overwritten by a retry.
    listing = k.kernels_list(mine=True, search=a.slug, page_size=100)
    if any(item.ref == "billina/" + a.slug for item in listing):
        raise ValueError(f"kernel already exists: {a.slug}")
    sha = subprocess.check_output(["git", "rev-parse", "--verify", a.commit + "^{commit}"], text=True).strip()
    refreshed = subprocess.check_output(["git", "ls-remote", "--heads", "origin"], text=True)
    remote_tips = {line.split()[0] for line in refreshed.splitlines()}
    if sha not in remote_tips:
        raise ValueError("pin a published branch tip so the kernel can clone the exact code")
    stage = subprocess.check_output(["git", "show", f"{sha}:scripts/rl/stage_main.py"], text=True)
    env = {k: str(v) for k, v in {
        "HB_BOUNDARY": a.boundary, "HB_GRPO_STEPS": a.target, "HB_ARMS": a.arms,
        "HB_FIRST": a.first, "HB_COUNT": a.count}.items()}
    source = stage.replace('MODE = "smoke"', f'os.environ.update({env!r})\nMODE = "{a.mode}"', 1)
    source = source.replace('COMMIT = "main"', f'COMMIT = "{sha}"', 1)
    meta = dict(id="billina/" + a.slug, title=a.slug, code_file="main.py", language="python", kernel_type="script",
                is_private=True, enable_gpu=True, enable_tpu=False, enable_internet=True, dataset_sources=[],
                kernel_sources=["billina/" + s for s in a.source], competition_sources=[], model_sources=[],
                machine_shape="NvidiaTeslaT4")
    receipt = {"utc": now.isoformat(), "commit": sha, "env": env, "mode": a.mode, "metadata": meta,
               "used_s": used, "reserved_s": reserved, "remaining_under_cap_s": remaining,
               "refresh_utc": q.quota_refresh_time.isoformat(), "timeout_s": a.timeout}
    print(json.dumps(receipt), flush=True)
    with tempfile.TemporaryDirectory() as d:
        Path(d, "main.py").write_text(source)
        Path(d, "kernel-metadata.json").write_text(json.dumps(meta))
        response = k.kernels_push(d, timeout=str(a.timeout), acc="NvidiaTeslaT4")
    if response is None or response.error or response.invalidKernelSources:
        raise RuntimeError(f"Kaggle rejected the stage or its inputs: {response}")
    print(f"submitted {meta['id']} at {sha}", flush=True)


if __name__ == "__main__":
    main()
