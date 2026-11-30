"""The SFT study's helper scripts: offline next-action scoring and the abort filter of the results tables."""

from __future__ import annotations

import importlib.util
import json
import pathlib
import sys

import httpx

SCRIPTS = pathlib.Path(__file__).resolve().parents[1] / "scripts"


def _load(name: str):
    sys.path.insert(0, str(SCRIPTS))
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def _call(name: str, args: dict) -> dict:
    return {"role": "assistant", "content": "",
            "tool_calls": [{"id": "c", "type": "function",
                            "function": {"name": name, "arguments": json.dumps(args)}}]}


def test_first_call_reads_name_and_arguments() -> None:
    mod = _load("sft_offline_eval")
    assert mod.first_call(_call("get_room", {"room_id": "R-1"})) == ("get_room", {"room_id": "R-1"})
    assert mod.first_call({"role": "assistant", "content": "<think>"}) == (None, None)
    broken = {"tool_calls": [{"function": {"name": "reply", "arguments": "{not json"}}]}
    assert mod.first_call(broken) == ("reply", None)


def test_offline_eval_scores_against_the_majority_baseline(tmp_path, monkeypatch) -> None:
    mod = _load("sft_offline_eval")
    rows = [{"messages": [{"role": "user", "content": "x"}, _call(t, a)], "tools": []}
            for t, a in [("list_tickets", {}), ("list_tickets", {}), ("get_room", {"room_id": "R-1"})]]
    data = tmp_path / "valid.jsonl"
    data.write_text("\n".join(json.dumps(r) for r in rows))
    # a model that always answers list_tickets {}: right on the majority, wrong elsewhere
    transport = httpx.MockTransport(lambda req: httpx.Response(200, json={"choices": [
        {"message": _call("list_tickets", {})}]}))
    real = httpx.Client
    monkeypatch.setattr(mod.httpx, "Client", lambda **kw: real(transport=transport, **kw))
    out = tmp_path / "o.json"
    monkeypatch.setattr(sys, "argv", ["x", "--data", str(data), "--base-url", "http://m/v1", "--label", "t",
                                      "--out", str(out)])
    mod.main()
    s = json.loads(out.read_text())["summary"]
    assert abs(s["tool_name_accuracy"] - 2 / 3) < 1e-9
    assert abs(s["majority_baseline"] - 2 / 3) < 1e-9
    assert s["name_accuracy_without_majority"] == 0.0
    assert s["no_call"] == 0.0


def test_results_leave_out_aborted_runs() -> None:
    mod = _load("sft_results")
    assert mod.aborted({"end_reason": "abort:llm_errors (ConnectError)"})
    assert not mod.aborted({"end_reason": "horizon"})
    assert not mod.aborted({})
