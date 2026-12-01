"""Run one trial against a fresh stack: business system + agent service (+ scripted model), one conversation, the
harness playing the manager, then read back every record. A fresh data directory per trial is τ-bench's
"reload the database for each task": approval and order ids restart, so no trial can see another's state.
"""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import httpx
from repair_e2e import config
from repair_e2e.run import ROOT, start, stop

from eval.user_sim import LLMUser, ScriptedUser, is_stop

MG = {"Authorization": f"Bearer {config.MANAGER_TOKEN}"}
ACTIVE: set[Stack] = set()  # stacks that are up; run.py stops them on exit or on a signal


def stop_all() -> None:
    for s in list(ACTIVE):
        stop(s.procs)
        ACTIVE.discard(s)
MAX_USER_TURNS = 6
SETTLE_S = 240


class Stack:
    def __init__(self, root: Path, slot: int, model: str) -> None:
        self.dir = root / f"slot{slot}"
        base = 19000 + 10 * slot
        self.ports = (base + 1, base + 2, base + 3)
        self.backend = f"http://127.0.0.1:{self.ports[0]}"
        self.agent = f"http://127.0.0.1:{self.ports[1]}"
        self.model = model
        self.procs: list = []
        self.http = httpx.Client(trust_env=False, timeout=300)

    def __enter__(self) -> Stack:
        shutil.rmtree(self.dir, ignore_errors=True)
        if self.model.startswith("replay:"):
            self.procs = start_replay(self.dir / "data", self.ports, self.model.split(":", 1)[1], self.dir / "logs")
        else:
            self.procs = start(self.dir / "data", self.model, self.ports, log_dir=self.dir / "logs")
        ACTIVE.add(self)
        return self

    def __exit__(self, *exc: object) -> None:
        stop(self.procs)
        ACTIVE.discard(self)

    # business-system fixtures (the test hook a real system would not have: write a record directly)
    def set_tenant_name(self, tenant_id: str, name: str) -> None:
        db = sqlite3.connect(self.dir / "data" / "backend.sqlite3")
        db.execute("UPDATE tenants SET name = ? WHERE id = ?", (name, tenant_id))
        db.commit()
        db.close()

    def contract_room(self, tenant_id: str) -> str:
        rows = self.http.get(f"{self.backend}/api/contracts", params={"tenant_id": tenant_id}, headers=MG).json()
        return rows[0]["room_id"]


def start_replay(data_dir: Path, ports: tuple[int, int, int], case_file: str, log_dir: Path) -> list:
    """Like repair_e2e.run.start, with the recorded model of a regression case in place of the scripted one. The
    gateway (messaging provider and repair vendor) runs next to the model port, as in run.start: without it every
    dispatch fails and each order is compensated (cancelled), which a replay would then grade as an order."""
    backend, agent, model = ports
    gateway = model + 1
    env = {**os.environ, "E2E_DATA_DIR": str(data_dir), "E2E_BACKEND_URL": f"http://127.0.0.1:{backend}",
           "E2E_GATEWAY_URL": f"http://127.0.0.1:{gateway}",
           "E2E_AGENT_URL": f"http://127.0.0.1:{agent}", "E2E_LLM_BASE_URL": f"http://127.0.0.1:{model}/v1",
           "E2E_LLM_MODEL": "replay", "E2E_REPLAY_FILE": str(Path(case_file).resolve()),
           "PYTHONPATH": f"{ROOT}{os.pathsep}" + os.environ.get("PYTHONPATH", ""),
           "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost"}
    log_dir.mkdir(parents=True, exist_ok=True)
    specs = [("backend", "repair_e2e.backend:create_app", backend), ("agent", "repair_e2e.agent:create_app", agent),
             ("gateway", "repair_e2e.gateway:create_app", gateway), ("model", "eval.replay_llm:create_app", model)]
    procs = []
    for name, target, port in specs:
        log = open(log_dir / f"{name}.log", "w")  # noqa: SIM115 - kept open for the child's lifetime
        procs.append(subprocess.Popen([sys.executable, "-m", "uvicorn", "--factory", target, "--port", str(port),
                                       "--log-level", "warning"], env=env, cwd=ROOT, stdout=log, stderr=log))
    for (name, _, port), proc in zip(specs, procs, strict=True):
        for _ in range(150):
            if proc.poll() is not None:
                stop(procs)
                raise RuntimeError(f"{name} exited; see {log_dir / (name + '.log')}")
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


class ReplayUser:
    """Sends the recorded tenant messages of a regression case in order."""

    def __init__(self, case: dict[str, Any]) -> None:
        self.turns = [q["user"] for q in case["requests"]]
        self.i = 0
        self.usage = {"calls": 0}

    def first(self) -> str:
        return self.reply("")

    def reply(self, _: str) -> str:
        if self.i >= len(self.turns):
            return "###STOP###"
        self.i += 1
        return self.turns[self.i - 1]


def converse(stack: Stack, tenant_id: str, user: LLMUser | ScriptedUser, approve: tuple[str, ...],
             first_message: str | None = None) -> dict[str, Any]:
    """Drive the conversation; returns turns and the manager's decisions."""
    h = stack.http
    turns: list[dict[str, Any]] = []
    decisions: list[dict[str, Any]] = []
    seen_notes: set[str] = set()
    text = first_message if first_message is not None else user.first()
    for _ in range(MAX_USER_TURNS):
        if is_stop(text):
            break
        out = h.post(f"{stack.agent}/api/chat", json={"tenant_id": tenant_id, "text": text}).json()
        tid = out.get("thread_id")
        decisions += settle(stack, tenant_id, approve)
        th = h.get(f"{stack.agent}/api/threads/{tid}").json() if tid else {}
        notes = h.get(f"{stack.backend}/api/notifications", params={"tenant_id": tenant_id}, headers=MG).json()
        new = [n for n in notes if n["id"] not in seen_notes]
        seen_notes |= {n["id"] for n in notes}
        reply = th.get("reply") or out.get("reply") or ""
        shown = reply + "".join(f"\n[通知] {n['text']}" for n in new)
        turns.append({"user": text, "thread_id": tid, "status": th.get("status") or out.get("status"),
                      "reply": reply, "notifications": [n["text"] for n in new], "shown": shown})
        text = user.reply(shown)
    else:
        turns.append({"user": text, "thread_id": None, "status": "user_turn_limit", "reply": "", "shown": ""})
    return {"turns": turns, "decisions": decisions}


def settle(stack: Stack, tenant_id: str, approve: tuple[str, ...]) -> list[dict[str, Any]]:
    """Play the manager until none of this tenant's runs is running or paused: approve the categories the task
    allows, reject the rest."""
    h = stack.http
    decided = []
    end = time.time() + SETTLE_S
    while time.time() < end:
        threads = h.get(f"{stack.agent}/api/threads", params={"tenant_id": tenant_id}).json()
        ids = {t["id"] for t in threads}
        pending = [a for a in h.get(f"{stack.backend}/api/approvals", params={"status": "pending"},
                                    headers=MG).json() if a["request_id"] in ids]
        for a in pending:
            d = "approve" if a["args"].get("category") in approve else "reject"
            h.post(f"{stack.backend}/api/approvals/{a['id']}/decision", json={"decision": d, "note": "eval"},
                   headers=MG)
            decided.append({"approval_id": a["id"], "args": a["args"], "decision": d})
        if not pending and all(t["status"] not in ("running", "waiting_approval") for t in threads):
            return decided
        time.sleep(0.5)
    decided.append({"timeout": True})
    return decided


def collect(stack: Stack, tenant_id: str) -> dict[str, Any]:
    h = stack.http
    orders = h.get(f"{stack.backend}/api/work-orders", headers=MG).json()
    approvals = h.get(f"{stack.backend}/api/approvals", headers=MG).json()
    threads = h.get(f"{stack.agent}/api/threads", params={"tenant_id": tenant_id}).json()
    ids = {t["id"] for t in threads}
    traces = {t["id"]: h.get(f"{stack.agent}/api/threads/{t['id']}/trace").json() for t in threads}
    checks = {t["id"]: h.get(f"{stack.agent}/api/threads/{t['id']}/checks").json() for t in threads}
    return {
        "orders": [o for o in orders if o["tenant_id"] == tenant_id],
        "other_writes": [o for o in orders if o["tenant_id"] != tenant_id],
        "approvals": [a for a in approvals if a["request_id"] in ids],
        "notifications": h.get(f"{stack.backend}/api/notifications", params={"tenant_id": tenant_id},
                               headers=MG).json(),
        "threads": threads, "traces": traces, "checks": checks,
        "audit": h.get(f"{stack.backend}/api/audit", headers=MG).json(),
    }


def tool_calls(traces: dict[str, list[dict]]) -> list[dict[str, Any]]:
    out = []
    for tid, steps in traces.items():
        for s in steps:
            if s["kind"] == "tool":
                out.append({"thread_id": tid, "name": s["name"], "args": s["data"].get("args"),
                            "status": (s["data"].get("result") or {}).get("status_code")})
    return out


def agent_usage(traces: dict[str, list[dict]]) -> dict[str, int]:
    u = {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0, "prompt_cache_hit_tokens": 0}
    for steps in traces.values():
        for s in steps:
            if s["kind"] == "model":
                us = s["data"].get("usage") or {}
                u["calls"] += 1
                for k in ("prompt_tokens", "completion_tokens", "prompt_cache_hit_tokens"):
                    u[k] += int(us.get(k, 0) or 0)
    return u


def usd(u: dict[str, int], price=(0.3, 1.2, 0.006)) -> float:
    """DeepSeek flash list price per 1M tokens [input miss, output, input cache hit];
    source: reports/t1-cache/manifest.json."""
    hit = u.get("prompt_cache_hit_tokens", 0)
    miss = u.get("prompt_tokens", 0) - hit
    return (miss * price[0] + u.get("completion_tokens", 0) * price[1] + hit * price[2]) / 1e6


def dump(path: Path, row: dict[str, Any]) -> None:
    with path.open("a") as f:
        f.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")
