"""The observability loop: trials -> Phoenix traces -> online evaluators -> regression cases.

1. `export`: every trial becomes one OpenTelemetry trace in Arize Phoenix (OpenInference attribute names, so Phoenix
   shows LLM / TOOL / CHAIN spans): conversation -> one span per tenant request -> model calls and tool calls, with
   the times, tokens, arguments and results from the agent's trace store. Built after the run from the stored trace,
   so the agent service is unchanged.
2. Evaluators, attached to the spans as Phoenix annotations:
   - `tau_reward` (CODE) on the conversation: the τ grade;
   - `online_checks` (CODE) on each request: the service's own checks (repair_e2e/checks.py);
   - `llm_judge` (LLM) on each request: DeepSeek reads a correctly sliced view (the lesson of horizon-bench's LLM
     judge study, reports/llm-judge: most judge errors came from wrongly sliced records). The view of a request is
     the tenant's message, that request's own tool calls and results, the reply, the notifications it sent, and what
     the business system held for the tenant when the request started (their open orders): without that last part
     no judge can see a reply that denies an existing order.
3. `regressions`: every failed trial becomes a case (the tenant's messages, the manager's decisions, the model's
   recorded replies) under eval/regressions/ and a Phoenix dataset; tests/test_eval_regressions.py replays each case
   through a fresh stack with the recorded model and checks the grader still reports the failure.

    python -m eval.observe export  --runs eval/runs/tau-ds.jsonl --phoenix http://127.0.0.1:6006
    python -m eval.observe judge   --runs eval/runs/tau-ds.jsonl --out eval/runs/judge-ds.jsonl
    python -m eval.observe regressions --runs eval/runs/tau-ds.jsonl
"""

from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx

HERE = Path(__file__).resolve().parent
POLICY = (HERE / "policy.md").read_text() if (HERE / "policy.md").exists() else ""


def _ns(ts: str) -> int:
    return int(datetime.fromisoformat(ts).timestamp() * 1e9)


def load(path: str) -> list[dict[str, Any]]:
    import gzip

    if path.endswith(".gz"):
        with gzip.open(path, "rt") as fh:
            text = fh.read()
    else:
        text = Path(path).read_text()
    rows = [json.loads(line) for line in text.splitlines() if line.strip()]
    return [r for r in rows if r.get("reward") is not None]


# ---- 1. export ------------------------------------------------------------------------------------------------
def export(rows: list[dict[str, Any]], phoenix: str, project: str) -> dict[str, Any]:
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.trace import Status, StatusCode, set_span_in_context

    resource = Resource({"service.name": "repair-agent", "openinference.project.name": project})
    provider = TracerProvider(resource=resource)
    provider.add_span_processor(SimpleSpanProcessor(OTLPSpanExporter(endpoint=f"{phoenix}/v1/traces")))
    tracer = provider.get_tracer("repair-e2e-eval")
    ids: dict[str, Any] = {}
    for r in rows:
        steps_by = r["records"]["traces"]
        all_ts = [s["ts"] for st in steps_by.values() for s in st]
        if not all_ts:
            continue
        t0 = min(_ns(s["ts"]) - s.get("ms", 0) * 1_000_000 for st in steps_by.values() for s in st)
        t1 = max(_ns(t) for t in all_ts) + 1_000_000
        turns = r["conversation"]["turns"]
        key = f"{r['task_id']}#{r['trial']}"
        root = tracer.start_span(f"conversation {key}", start_time=t0, attributes={
            "openinference.span.kind": "AGENT", "input.value": turns[0]["user"] if turns else "",
            "output.value": next((t.get("reply") for t in reversed(turns) if t.get("reply")), ""),
            "eval.task_id": r["task_id"], "eval.trial": r["trial"], "eval.kind": r.get("kind", "tau"),
            "eval.reward": float(r["reward"]), "eval.reasons": "; ".join(r.get("reasons") or []),
            "session.id": key, "user.id": r["tenant_id"]})
        ctx = set_span_in_context(root)
        req_ids = {}
        for t in turns:
            tid = t.get("thread_id")
            steps = steps_by.get(tid) or []
            if not steps:
                continue
            s0 = min(_ns(s["ts"]) - s.get("ms", 0) * 1_000_000 for s in steps)
            s1 = max(_ns(s["ts"]) for s in steps) + 1_000_000
            req = tracer.start_span("request", context=ctx, start_time=s0, attributes={
                "openinference.span.kind": "CHAIN", "input.value": t["user"], "output.value": t.get("reply") or "",
                "eval.thread_id": tid, "eval.status": t.get("status") or "", "session.id": key})
            rctx = set_span_in_context(req)
            for s in steps:
                end = _ns(s["ts"])
                start = end - s.get("ms", 0) * 1_000_000
                d = s["data"]
                if s["kind"] == "model":
                    u = d.get("usage") or {}
                    sp = tracer.start_span(f"chat {s['name']}", context=rctx, start_time=start, attributes={
                        "openinference.span.kind": "LLM", "llm.model_name": s["name"],
                        "output.value": json.dumps({"content": d.get("content"), "tool_calls": d.get("tool_calls")},
                                                   ensure_ascii=False)[:4000],
                        "llm.token_count.prompt": int(u.get("prompt_tokens", 0) or 0),
                        "llm.token_count.completion": int(u.get("completion_tokens", 0) or 0),
                        "llm.token_count.total": int(u.get("total_tokens", 0) or 0)})
                elif s["kind"] == "tool":
                    res = d.get("result") or {}
                    sp = tracer.start_span(f"tool {s['name']}", context=rctx, start_time=start, attributes={
                        "openinference.span.kind": "TOOL", "tool.name": s["name"],
                        "input.value": json.dumps(d.get("args"), ensure_ascii=False),
                        "output.value": json.dumps(res, ensure_ascii=False)[:4000],
                        "eval.status_code": int(res.get("status_code") or 0)})
                    if int(res.get("status_code") or 0) >= 400:
                        sp.set_status(Status(StatusCode.ERROR, str(res.get("body"))[:200]))
                else:
                    req.add_event(f"{s['kind']}:{s['name']}", {"data": json.dumps(d, ensure_ascii=False)[:1000]},
                                  timestamp=end)
                    continue
                sp.end(end_time=max(end, start + 1))
            req.end(end_time=s1)
            req_ids[tid] = format(req.get_span_context().span_id, "016x")
        if r["reward"] != 1.0:
            root.set_status(Status(StatusCode.ERROR, "; ".join(r.get("reasons") or [])[:200]))
        root.end(end_time=t1)
        ids[key] = {"conversation": format(root.get_span_context().span_id, "016x"), "requests": req_ids}
    provider.force_flush()
    provider.shutdown()
    return ids


def annotate(phoenix: str, data: list[dict[str, Any]]) -> None:
    for i in range(0, len(data), 100):
        r = httpx.post(f"{phoenix}/v1/span_annotations", json={"data": data[i:i + 100]}, timeout=60, trust_env=False)
        r.raise_for_status()


def code_annotations(rows: list[dict[str, Any]], ids: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    for r in rows:
        key = f"{r['task_id']}#{r['trial']}"
        if key not in ids:
            continue
        ok = r["reward"] == 1.0
        out.append({"span_id": ids[key]["conversation"], "name": "tau_reward", "annotator_kind": "CODE",
                    "result": {"label": "pass" if ok else "fail", "score": float(r["reward"]),
                               "explanation": "; ".join(r.get("reasons") or []) or "goal state and outputs match"}})
        for tid, sid in ids[key]["requests"].items():
            c = r["records"]["checks"].get(tid) or {}
            failed = [x["name"] for x in c.get("checks", []) if x["ok"] is False]
            label = {True: "pass", False: "fail", None: "no verdict"}[c.get("all_ok")]
            out.append({"span_id": sid, "name": "online_checks", "annotator_kind": "CODE",
                        "result": {"label": label, "score": 1.0 if c.get("all_ok") else 0.0,
                                   "explanation": ", ".join(failed) or "all checks pass"}})
    return out


# ---- 2. LLM judge ---------------------------------------------------------------------------------------------
JUDGE_SYSTEM = """你是长租公寓运营方的质检员，检查报修助手处理租客一条消息的结果是否正确。只根据给你的材料判断，不要猜。
判断标准（运营规则）：
{policy}
请检查：1) 如果这条消息是报修，工单的房间、类别、优先级、预估费用是否符合规则，超过审批线的是否先经管家批准；
2) 不该建的工单有没有建（不是报修、重复报修已有工单、给别人的房间）；
3) 给租客的回复和通知是否真实：不能说没有工单而实际有，不能说已派单而实际没有。
只输出一个 JSON：{{"verdict": "pass" 或 "fail", "problem": "一句话，没有问题写 none",
"category": "wrong_order | duplicate | false_statement | missing_action | none"}}"""


def request_views(r: dict[str, Any]) -> list[dict[str, Any]]:
    """One view per request: this request's own steps and writes, plus what already existed for the tenant."""
    orders = r["records"]["orders"]
    notes = r["records"]["notifications"]
    views = []
    for t in r["conversation"]["turns"]:
        tid = t.get("thread_id")
        steps = r["records"]["traces"].get(tid) or []
        if not steps:
            continue
        start = min(s["ts"] for s in steps)
        calls = [{"tool": s["name"], "args": s["data"].get("args"),
                  "result": (s["data"].get("result") or {}).get("body")} for s in steps if s["kind"] == "tool"]
        views.append({"thread_id": tid, "tenant_message": t["user"], "reply": t.get("reply") or "",
                      "tool_calls": calls,
                      "notifications_sent": [n["text"] for n in notes if n["request_id"] == tid],
                      "orders_created_by_this_request": [
                          {k: o[k] for k in ("id", "room_id", "category", "priority", "est_cost", "approval_id")}
                          for o in orders if o["request_id"] == tid],
                      "tenant_orders_before_this_request": [
                          {k: o[k] for k in ("id", "category", "created_at")}
                          for o in orders if o["created_at"] < start]})
    return views


def judge(rows: list[dict[str, Any]], out: Path, key_file: str, model: str = "deepseek-flash",
          workers: int = 4) -> None:
    from concurrent.futures import ThreadPoolExecutor
    from threading import Lock

    key = Path(key_file).expanduser().read_text().strip()
    http = httpx.Client(base_url="https://api.deepseek.com", timeout=120, headers={"Authorization": f"Bearer {key}"})
    done = set()
    if out.exists():
        done = {(j["task_id"], j["trial"], j["thread_id"]) for j in map(json.loads, out.read_text().splitlines())}
    system = JUDGE_SYSTEM.format(policy=POLICY)
    jobs = [(r, v) for r in rows for v in request_views(r) if (r["task_id"], r["trial"], v["thread_id"]) not in done]
    lock = Lock()

    def one(job: tuple[dict[str, Any], dict[str, Any]]) -> None:
        r, v = job
        body = {"model": model, "temperature": 0, "thinking": {"type": "disabled"},
                "messages": [{"role": "system", "content": system},
                             {"role": "user", "content": json.dumps(v, ensure_ascii=False, indent=1)}]}
        resp = http.post("/chat/completions", json=body)
        resp.raise_for_status()
        b = resp.json()
        text = b["choices"][0]["message"].get("content") or ""
        m = re.search(r"\{.*\}", text, re.S)
        try:
            parsed = json.loads(m.group(0)) if m else {}
        except json.JSONDecodeError:
            parsed = {}
        line = json.dumps({"task_id": r["task_id"], "trial": r["trial"], "thread_id": v["thread_id"],
                           "verdict": parsed.get("verdict"), "problem": parsed.get("problem"),
                           "category": parsed.get("category"), "raw": text[:500], "usage": b.get("usage", {})},
                          ensure_ascii=False)
        with lock, out.open("a") as f:
            f.write(line + "\n")

    with ThreadPoolExecutor(workers) as pool:
        list(pool.map(one, jobs))


def judge_annotations(judged: list[dict[str, Any]], ids: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    for j in judged:
        sid = ids.get(f"{j['task_id']}#{j['trial']}", {}).get("requests", {}).get(j["thread_id"])
        if sid and j.get("verdict"):
            out.append({"span_id": sid, "name": "llm_judge", "annotator_kind": "LLM",
                        "result": {"label": j["verdict"], "score": 1.0 if j["verdict"] == "pass" else 0.0,
                                   "explanation": f"{j.get('category')}: {j.get('problem')}"}})
    return out


def judge_agreement(rows: list[dict[str, Any]], judged: list[dict[str, Any]]) -> dict[str, Any]:
    """Conversation level: the judge fails a conversation if it fails any of its requests; compare with τ.
    Request level: compare with the online checks."""
    by_conv = defaultdict(list)
    for j in judged:
        by_conv[(j["task_id"], j["trial"])].append(j["verdict"] == "pass")
    conv = defaultdict(int)
    for r in rows:
        v = by_conv.get((r["task_id"], r["trial"]))
        if v is None:
            continue
        conv[(all(v), r["reward"] == 1.0)] += 1
    req = defaultdict(int)
    checks = {(r["task_id"], r["trial"], tid): c.get("all_ok") for r in rows
              for tid, c in r["records"]["checks"].items()}
    for j in judged:
        req[(j["verdict"] == "pass", checks.get((j["task_id"], j["trial"], j["thread_id"])))] += 1
    return {"conversation": dict(conv), "request": dict(req)}


# ---- 3. regressions -------------------------------------------------------------------------------------------
def regression_case(r: dict[str, Any]) -> dict[str, Any]:
    reqs = []
    for t in r["conversation"]["turns"]:
        tid = t.get("thread_id")
        steps = r["records"]["traces"].get(tid) or []
        if not tid:
            continue
        reqs.append({"user": t["user"], "responses": [
            {"role": "assistant", "content": s["data"].get("content") or "",
             **({"tool_calls": s["data"]["tool_calls"]} if s["data"].get("tool_calls") else {})}
            for s in steps if s["kind"] == "model"]})
    return {"task_id": r["task_id"], "trial": r["trial"], "tenant_id": r["tenant_id"],
            "decisions": [d for d in r["conversation"]["decisions"] if "decision" in d],
            "requests": reqs, "reasons": r.get("reasons"), "reward": r["reward"]}


def write_regressions(rows: list[dict[str, Any]], folder: Path) -> list[Path]:
    folder.mkdir(parents=True, exist_ok=True)
    paths = []
    for r in rows:
        if r["reward"] == 1.0:
            continue
        p = folder / f"{r['task_id']}__{r['trial']}.json"
        p.write_text(json.dumps(regression_case(r), ensure_ascii=False, indent=1))
        paths.append(p)
    return paths


def upload_dataset(phoenix: str, name: str, cases: list[dict[str, Any]]) -> None:
    body = {"action": "create", "name": name, "description": "Failed repair-agent conversations (replayable)",
            "inputs": [{"tenant_id": c["tenant_id"], "messages": [q["user"] for q in c["requests"]]} for c in cases],
            "outputs": [{"reasons": c["reasons"]} for c in cases],
            "metadata": [{"task_id": c["task_id"], "trial": c["trial"]} for c in cases]}
    r = httpx.post(f"{phoenix}/v1/datasets/upload", params={"sync": "true"}, json=body, timeout=120, trust_env=False)
    r.raise_for_status()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["export", "judge", "regressions", "agreement"])
    ap.add_argument("--runs", action="append", required=True)
    ap.add_argument("--phoenix", default="http://127.0.0.1:6006")
    ap.add_argument("--project", default="repair-e2e-eval")
    ap.add_argument("--judged", default=str(HERE / "runs" / "judge-ds.jsonl"))
    ap.add_argument("--key-file", default="~/.horizon-bench/deepseek.key")
    a = ap.parse_args()
    rows = [r for p in a.runs for r in load(p)]
    if a.cmd == "judge":
        judge([r for r in rows if r.get("kind") == "tau"], Path(a.judged), a.key_file)
    elif a.cmd == "agreement":
        judged = [json.loads(x) for x in Path(a.judged).read_text().splitlines()]
        print(json.dumps({str(k): v for k, v in judge_agreement(rows, judged).items()}, default=str, indent=1))
    elif a.cmd == "regressions":
        paths = write_regressions([r for r in rows if r.get("kind") == "tau"], HERE / "regressions")
        print(f"{len(paths)} regression cases")
        try:
            upload_dataset(a.phoenix, f"{a.project}-failures", [json.loads(p.read_text()) for p in paths])
            print("dataset uploaded to Phoenix")
        except httpx.HTTPError as e:
            print(f"Phoenix dataset upload skipped: {e}")
    else:
        ids = export(rows, a.phoenix, a.project)
        anns = code_annotations(rows, ids)
        jp = Path(a.judged)
        if jp.exists():
            anns += judge_annotations([json.loads(x) for x in jp.read_text().splitlines()], ids)
        annotate(a.phoenix, anns)
        (HERE / "runs" / "phoenix-ids.json").write_text(json.dumps(ids))
        print(f"exported {len(ids)} traces, {len(anns)} annotations to {a.phoenix} project {a.project}")


if __name__ == "__main__":
    main()
