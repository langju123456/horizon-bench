"""Injection tests for the observation-length guard: a tool result far longer than the model should read at once.

The model here is a scripted function that follows the hints in the observation (as a careful model would), behind a
provider that rejects a prompt over the repo's default context budget (8,000 tokens, estimated as characters / 4,
``LLMConfig.context_budget_tokens``). It measures observation size per step and whether the task is finished; it does
not measure how well a real model reads a long observation.
"""

import json
import os
from pathlib import Path

import httpx
import pytest
from repair_e2e import config, guards
from repair_e2e.agent import Agent

ROOMS = [{"id": f"R-{i:04d}", "org": "org_a", "building": f"{i % 20 + 1}号楼", "number": f"{i % 30 + 1:02d}{i % 9 + 1}",
          "rent": 1999 if i == 250 else 2200 + (i * 37) % 2300, "deposit": 3000, "status": "vacant"}
         for i in range(400)]
CHEAP = ROOMS[250]  # the only room under 2,100: the lead's answer is on the seventh page of the concise listing
CONTEXT_BUDGET_TOKENS = 8000


class ContextOverflow(Exception):
    pass


def call(name, args, n):
    return {"role": "assistant", "content": "", "tool_calls": [
        {"id": f"c{n}", "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}]}


def finish(rooms):
    room = rooms[0] if rooms else None
    return {"role": "assistant", "content": f"有，{room['id']}，月租 {room['rent']} 元。" if room else "没有。"}


@pytest.fixture()
def rig(tmp_path, monkeypatch):
    a = Agent(tmp_path)

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/api/rooms":
            return httpx.Response(200, json=ROOMS)
        return httpx.Response(200, json={"work_orders": [], "approvals": [], "as_of": "now"})

    a.backend.http = httpx.Client(base_url="http://backend", transport=httpx.MockTransport(handler))
    a.obs_tokens, a.model_calls = [], 0

    def chat(msgs, tools):
        a.model_calls += 1
        a.obs_tokens = [len(m["content"]) / 4 for m in msgs if m.get("role") == "tool"]
        if len(json.dumps(msgs, ensure_ascii=False)) / 4 > CONTEXT_BUDGET_TOKENS:
            raise ContextOverflow("prompt over the context budget")
        tool_msgs = [json.loads(m["content"]) for m in msgs if m.get("role") == "tool"]
        if not tool_msgs:
            return call("list_vacant_rooms", {"response_format": "concise"}, 1), {}
        last, body = len(tool_msgs), tool_msgs[-1]["body"]
        rows = body["items"] if isinstance(body, dict) and "items" in body else body
        hit = [r for r in rows if r["rent"] < 2100]
        if hit:
            return finish(hit), {}
        page = body.get("page") if isinstance(body, dict) else None
        if page and page.get("next_offset") is not None:  # follow the hint in the observation
            args = {"response_format": "concise", "offset": page["next_offset"]}
            return call("list_vacant_rooms", args, last + 1), {}
        return finish([]), {}
    monkeypatch.setattr(a.model, "chat", chat)
    monkeypatch.setattr(config, "MAX_MODEL_TURNS", 30)
    monkeypatch.setattr(config, "LOOP_GUARD", False)
    return a


def record(name, agent, out):
    """With PREVENTION_REPORT_DIR set, keep the replay's numbers for the report."""
    if os.environ.get("PREVENTION_REPORT_DIR"):
        path = Path(os.environ["PREVENTION_REPORT_DIR"]) / "observation_replay.json"
        data = json.loads(path.read_text()) if path.exists() else {}
        obs = agent.obs_tokens
        data[name] = {"status": out["status"], "model_calls": agent.model_calls, "observations": len(obs),
                      "mean_obs_tokens_est": round(sum(obs) / len(obs), 1) if obs else 0,
                      "max_obs_tokens_est": round(max(obs), 1) if obs else 0,
                      "total_obs_tokens_est": round(sum(obs), 1)}
        path.write_text(json.dumps(data, indent=1, ensure_ascii=False))


def lead_request(agent):
    return agent.start({"role": "lead", "id": "L-1", "org": "org_a"}, "有没有 2100 元以下的空房")


def test_without_the_guard_one_huge_observation_overflows_the_context(rig, monkeypatch):
    monkeypatch.setattr(config, "OBS_GUARD", False)
    out = lead_request(rig)
    record("unguarded", rig, out)
    assert out["status"] == "error"  # the second model call carries 400 rooms and the provider rejects it
    assert rig.model_calls == 2 and max(rig.obs_tokens) > CONTEXT_BUDGET_TOKENS


def test_with_the_guard_the_observation_is_cut_and_the_model_pages_to_the_answer(rig):
    out = lead_request(rig)
    record("guarded", rig, out)
    assert out["status"] == "done" and CHEAP["id"] in out["reply"]
    assert rig.metrics["obs_guard.shortened"] >= 1
    assert max(rig.obs_tokens) <= config.OBS_MAX_CHARS / 2  # json.dumps escapes CJK: len() counts the escaped form


def test_shape_observation_cuts_at_a_whole_item_and_says_how_to_continue():
    result = {"status_code": 200, "body": ROOMS}
    out = guards.shape_observation("list_vacant_rooms", {}, result)
    body = out["body"]
    assert len(json.dumps(out, ensure_ascii=False)) <= config.OBS_MAX_CHARS
    assert body["page"]["total"] == 400 and body["page"]["returned"] == len(body["items"])
    hint = body["page"]["hint"]
    assert f"offset={body['page']['next_offset']}" in hint and "list_vacant_rooms" in hint
    assert all(set(r) == set(ROOMS[0]) for r in body["items"])  # items are whole, not cut mid-record


def test_paging_arguments_and_concise_format():
    result = {"status_code": 200, "body": ROOMS}
    args = {"limit": 5, "offset": 10, "response_format": "concise"}
    out = guards.shape_observation("list_vacant_rooms", args, result)
    items = out["body"]["items"]
    assert [r["id"] for r in items] == [r["id"] for r in ROOMS[10:15]]
    assert set(items[0]) == set(guards.CONCISE["list_vacant_rooms"])
    assert out["body"]["page"]["next_offset"] == 15


def test_a_short_result_is_returned_unchanged():
    result = {"status_code": 200, "body": ROOMS[:3]}
    assert guards.shape_observation("list_vacant_rooms", {}, result) is result


def test_dict_results_keep_their_other_fields_and_unpaged_tools_say_so():
    orders = [{"id": f"W-{i}", "notes": "x" * 200} for i in range(60)]
    body = {"tenant_id": "U-1", "as_of": "t", "work_orders": orders}
    out = guards.shape_observation("get_my_open_items", {}, {"status_code": 200, "body": body})["body"]
    assert out["tenant_id"] == "U-1" and out["page"]["total"] == 60 and len(out["work_orders"]) < 60
    out = guards.shape_observation("get_inspection", {}, {"status_code": 200, "body": ROOMS})["body"]
    assert "不支持翻页" in out["page"]["hint"]
    big = guards.shape_observation("get_tenant", {}, {"status_code": 200, "body": {"x": "y" * 9000}})["body"]
    assert big["truncated"] and big["chars_shown"] == config.OBS_MAX_CHARS
