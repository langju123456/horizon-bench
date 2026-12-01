"""Start the services: business system (8101), agent service (8102), external providers (8104: messaging gateway and
repair vendor) and, with --scripted, the scripted model (8103). With --deepseek the agent talks to DeepSeek; the key
is read from ~/.horizon-bench/deepseek.key.

    python -m repair_e2e.run --scripted          # deterministic, no key needed
    python -m repair_e2e.run --deepseek          # real model
"""

from __future__ import annotations

import argparse
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]


def _env(data_dir: Path, model: str, ports: tuple[int, ...], extra_env: dict[str, str] | None) -> dict[str, str]:
    backend, agent, fake = ports[:3]
    gateway = ports[3] if len(ports) > 3 else fake + 1
    env = {**os.environ, "E2E_DATA_DIR": str(data_dir), "E2E_BACKEND_URL": f"http://127.0.0.1:{backend}",
           "E2E_AGENT_URL": f"http://127.0.0.1:{agent}", "E2E_GATEWAY_URL": f"http://127.0.0.1:{gateway}",
           **(extra_env or {}), "PYTHONPATH": f"{ROOT}{os.pathsep}" +
           os.environ.get("PYTHONPATH", ""), "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost"}
    if model == "deepseek":
        env.update({"E2E_LLM_BASE_URL": "https://api.deepseek.com", "E2E_LLM_MODEL": "deepseek-flash",
                    "E2E_LLM_KEY_FILE": str(Path("~/.horizon-bench/deepseek.key").expanduser())})
    else:
        env.update({"E2E_LLM_BASE_URL": f"http://127.0.0.1:{fake}/v1", "E2E_LLM_MODEL": "scripted"})
    return env


def _specs(model: str, ports: tuple[int, ...]) -> list[tuple[str, str, int]]:
    backend, agent, fake = ports[:3]
    gateway = ports[3] if len(ports) > 3 else fake + 1
    specs = [("backend", "repair_e2e.backend:create_app", backend), ("agent", "repair_e2e.agent:create_app", agent),
             ("gateway", "repair_e2e.gateway:create_app", gateway)]
    if model != "deepseek":
        specs.append(("model", "repair_e2e.fake_llm:create_app", fake))
    return specs


def _spawn(specs: list[tuple[str, str, int]], env: dict[str, str], log_dir: Path) -> list[subprocess.Popen]:
    procs = []
    for name, target, port in specs:
        log = open(log_dir / f"{name}.log", "a")  # noqa: SIM115 - kept open for the child's lifetime
        procs.append(subprocess.Popen([sys.executable, "-m", "uvicorn", "--factory", target, "--port", str(port),
                                       "--log-level", "warning"], env=env, cwd=ROOT, stdout=log, stderr=log))
    for (name, _, port), proc in zip(specs, procs, strict=True):
        # Ready means: our child is alive and it is the process answering on the port. A process left over from an
        # earlier run would answer too, with older code (see BUGS.md #4).
        for _ in range(150):
            if proc.poll() is not None:
                stop(procs)
                raise RuntimeError(f"{name} exited (port {port} taken?); see {log_dir / (name + '.log')}")
            try:
                r = httpx.get(f"http://127.0.0.1:{port}/api/health", timeout=1, trust_env=False)
                if r.status_code == 200 and r.json().get("pid") == proc.pid:
                    break
            except (httpx.HTTPError, ValueError):
                pass
            time.sleep(0.2)
        else:
            stop(procs)
            raise RuntimeError(f"{name} on port {port} did not become ready; see {log_dir}")
    return procs


def start(data_dir: Path, model: str, ports: tuple[int, ...] = (8101, 8102, 8103, 8104),
          log_dir: Path | None = None, extra_env: dict[str, str] | None = None) -> list[subprocess.Popen]:
    """Start every service; returns [backend, agent, gateway, (model)]."""
    log_dir = log_dir or data_dir
    log_dir.mkdir(parents=True, exist_ok=True)
    return _spawn(_specs(model, ports), _env(data_dir, model, ports, extra_env), log_dir)


def restart(name: str, data_dir: Path, model: str, ports: tuple[int, ...],
            extra_env: dict[str, str] | None = None) -> subprocess.Popen:
    """Start one service again (same data dir, same port), e.g. the agent after a test killed it."""
    spec = [s for s in _specs(model, ports) if s[0] == name]
    return _spawn(spec, _env(data_dir, model, ports, extra_env), data_dir)[0]


def stop(procs: list[subprocess.Popen]) -> None:
    for p in procs:
        p.send_signal(signal.SIGTERM)
    for p in procs:
        try:
            p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            p.kill()


def main() -> None:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--scripted", action="store_true")
    g.add_argument("--deepseek", action="store_true")
    ap.add_argument("--data-dir", default=str(ROOT / ".data"))
    a = ap.parse_args()
    procs = start(Path(a.data_dir), "deepseek" if a.deepseek else "scripted")

    def on_term(*_: object) -> None:  # `kill <launcher>` must take the services down with it (BUGS.md #4)
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, on_term)
    print("tenant chat:  http://127.0.0.1:8102/\nmanager:      http://127.0.0.1:8102/console", flush=True)
    try:
        while all(p.poll() is None for p in procs):
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        stop(procs)


if __name__ == "__main__":
    main()
