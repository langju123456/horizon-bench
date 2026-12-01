"""A scripted model behind an OpenAI-compatible /v1/chat/completions, for deterministic tests and recordings.

It plays each procedure from the tool results it sees, the way a careful model would; the agent service talks to
it exactly as it talks to DeepSeek. Which procedure it plays is read from the tools it is offered (the agent's
router decides those). Modes for negative tests (``POST /v1/_mode``):

- ``skip_approval``: try an over-threshold work order without approval first (must be refused, nothing written);
- ``pad_deduction``: put a deduction with no evidence into the deposit settlement first (must be refused);
- ``slow:<seconds>``: answer late, so a test can kill the agent mid-run;
- ``no_context``: ignore the tenant's records given at the start of the turn (as a model that does not read them
  would), so the business system's duplicate guard is what stops a repeated request.

Within a conversation it reads only the current turn (from the last tenant message on) plus the records the agent
service puts in front of it; the earlier turns' replies are used only to see whether it asked "是不是 W-…？".
"""

from __future__ import annotations

import asyncio
import json
import os
import re
from typing import Any

from fastapi import FastAPI, Request

THRESHOLD = 500


def _calls(messages: list[dict[str, Any]]) -> list[tuple[str, dict[str, Any], Any]]:
    """(tool name, args, parsed result) for every tool call answered so far, in order."""
    names = {}
    for m in messages:
        for c in m.get("tool_calls") or []:
            names[c["id"]] = (c["function"]["name"], json.loads(c["function"].get("arguments") or "{}"))
    out = []
    for m in messages:
        if m.get("role") == "tool" and m.get("tool_call_id") in names:
            name, args = names[m["tool_call_id"]]
            try:
                result = json.loads(m["content"])
            except (TypeError, json.JSONDecodeError):
                result = m.get("content")
            out.append((name, args, result))
    return out


CONTEXT_MARK = "【业务系统记录】"
CONFIRM = ("是的", "对", "是同一", "就是", "嗯", "没错")
DIFFERENT = ("不是", "另一", "别的", "另外一")


def _records(messages: list[dict[str, Any]]) -> dict[str, Any]:
    for m in messages:
        if m.get("role") == "system" and (m.get("content") or "").startswith(CONTEXT_MARK):
            try:
                return json.loads(m["content"].split("\n", 1)[1])
            except (IndexError, json.JSONDecodeError):
                return {}
    return {}


class Script:
    def __init__(self, messages: list[dict[str, Any]], mode: str) -> None:
        users = [i for i, m in enumerate(messages) if m.get("role") == "user"]
        start = users[-1] if users else 0
        turn = messages[start:]
        self.text = messages[start]["content"] if users else ""
        self.earlier = [m for m in messages[:start] if m.get("role") in ("user", "assistant")]
        self.records = {} if mode == "no_context" else _records(messages)
        self.done = _calls(turn)
        self.last = {name: (args, res) for name, args, res in self.done}
        self.n = sum(1 for m in messages if m.get("role") == "assistant")
        self.mode = mode

    def call(self, name: str, **args: Any) -> dict[str, Any]:
        return {"role": "assistant", "content": "", "tool_calls": [
            {"id": f"call_{self.n + 1}", "type": "function",
             "function": {"name": name, "arguments": json.dumps(args, ensure_ascii=False)}}]}

    @staticmethod
    def say(content: str) -> dict[str, Any]:
        return {"role": "assistant", "content": content}

    def ok(self, name: str) -> bool:
        return name in self.last and self.last[name][1].get("status_code", 500) < 300

    def body(self, name: str) -> Any:
        return self.last[name][1]["body"]

    def count(self, name: str) -> int:
        return sum(1 for n, _, _ in self.done if n == name)

    # ---- repair ------------------------------------------------------------------------------------------
    def asked_same(self) -> str | None:
        """The id this conversation's previous reply asked about ("是不是 W-0001 这件事？"), if it did."""
        prev = next((m["content"] for m in reversed(self.earlier) if m.get("role") == "assistant"), "")
        m = re.search(r"是不是 ?((W|AP)-\d{4})", prev or "")
        return m.group(1) if m else None

    def open_like(self, room: str, category: str) -> dict[str, Any] | None:
        for o in self.records.get("work_orders", []):
            if o.get("category") == category and o.get("status") in ("created", "dispatched", "accepted"):
                return {"id": o["id"], "label": o.get("label") or category, "status": o["status"]}
        for a in self.records.get("approvals", []):
            if a["args"].get("category") == category and a["status"] in ("pending", "rejected"):
                return {"id": a["id"], "label": category, "status": a["status"]}
        return None

    def ask_same(self, ref: str, label: str) -> dict[str, Any]:
        return self.say(f"您之前已经报过：{ref}（{label}）还没处理完。您说的是不是 {ref} 这件事？"
                        "是的话我把情况补充到这张单上；如果是另一个问题，请告诉我。")

    def followup(self) -> dict[str, Any] | None:
        """A message about earlier repairs: a yes/no to the duplicate question, or a thank-you / progress question."""
        ref = self.asked_same()
        if ref and ref.startswith("W-") and any(k in self.text for k in CONFIRM) \
                and not any(k in self.text for k in DIFFERENT):
            if "add_order_note" not in self.last:
                return self.call("add_order_note", work_order_id=ref, text=f"租客再次反映：{self.text}")
            if self.ok("add_order_note"):
                return self.say(f"好的，已把您的补充记到工单 {ref} 上，管家和师傅会看到，不另开新单。")
            return self.say("补充没能记上，管家会联系您。")
        return None

    def repair(self) -> dict[str, Any]:
        done = self.followup()
        if done:
            return done
        for tool in ("get_tenant", "get_contract", "get_repair_catalog"):
            if tool not in self.last:
                return self.call(tool)
        room = self.body("get_contract")[0]["room_id"]
        catalog = self.body("get_repair_catalog")
        item = next((c for c in catalog if any(k in self.text for k in c["keywords"])), None)
        confirm_new = bool(self.asked_same()) and any(k in self.text for k in DIFFERENT)
        if item is None and confirm_new:  # "不是，是另一处": the repair is the one asked about before
            prev = next((m["content"] for m in reversed(self.earlier) if m.get("role") == "user"), "")
            item = next((c for c in catalog if any(k in prev for k in c["keywords"])), None)
        if item is None:
            known = self.records.get("work_orders") or self.records.get("approvals")
            if known:  # a follow-up about what the tenant already has: answer from the records
                parts = [f"{o['id']}（{o.get('label') or o['category']}，{o['status']}）"
                         for o in self.records.get("work_orders", [])]
                parts += [f"审批单 {a['id']}（{a['status']}）" for a in self.records.get("approvals", [])
                          if a["status"] == "pending"]
                return self.say(f"您的报修记录：{'；'.join(parts)}。有新情况随时告诉我。")
            if "notify_tenant" not in self.last:
                return self.call("notify_tenant", text="已收到您的消息，暂时无法判断维修类别，管家会尽快联系您。")
            return self.say("已收到，管家会尽快联系您确认情况。")
        same = None if confirm_new else self.open_like(room, item["category"])
        if same and same["status"] == "rejected":
            return self.say(f"这项维修管家已经看过（审批单 {same['id']} 未通过），管家会直接联系您商量。")
        if same and same["id"].startswith("AP-"):
            return self.say(f"这项维修已经在等管家审批（审批单 {same['id']}），结果出来会第一时间通知您。")
        if same:
            return self.ask_same(same["id"], same["label"])
        for name in ("create_work_order", "request_approval"):
            if name in self.last and self.last[name][1].get("status_code") == 200 \
                    and (self.last[name][1].get("body") or {}).get("duplicate_of"):
                b = self.last[name][1]["body"]
                return self.ask_same(b["duplicate_of"], (b.get("work_order") or {}).get("label") or item["label"])
        extra = {"confirm_new": True, "confirm_reason": self.text} if confirm_new else {}
        order = {"room_id": room, "category": item["category"], "priority": "urgent" if item["urgent"] else "normal",
                 "est_cost": item["standard_cost"], **extra}
        if "create_work_order" in self.last:
            res = self.last["create_work_order"][1]
            if res["status_code"] < 300:
                wid = res["body"]["work_order_id"]
                if "notify_tenant" not in self.last:
                    note = f"您的报修已派单，工单号 {wid}（{item['label']}），维修师傅会联系您约上门时间。"
                    return self.call("notify_tenant", text=note)
                return self.say(f"已为您派单，工单号 {wid}，师傅会尽快联系您。")
            err = (res.get("body") or {}).get("error")
            if err == "dispatch_failed":
                return self.say("暂时没能派出维修师傅，管家会尽快联系您安排。")
            if err == "request_cancelled":
                return self.say("这条报修已经取消了。")
        if item["standard_cost"] > THRESHOLD:
            if self.mode == "skip_approval" and "create_work_order" not in self.last:
                return self.call("create_work_order", **order)  # tries without approval: must be refused
            if "request_approval" not in self.last:
                return self.call("request_approval", **order,
                                 reason=f"{item['label']}，标准费用 {item['standard_cost']} 元")
            res = self.body("request_approval")
            decision = res["status"]
            if decision == "stale" and "price_changed" in " ".join(res.get("reasons", [])) \
                    and self.count("request_approval") < 2:
                if self.count("get_repair_catalog") < 2:
                    return self.call("get_repair_catalog")  # the price moved: read it again
                return self.call("request_approval", **order,
                                 reason=f"{item['label']}，价格已调整为 {item['standard_cost']} 元，重新申请")
            if decision != "approved":
                if decision == "withdrawn":
                    return self.say("这条报修已经取消，不再派单。")
                if "notify_tenant" not in self.last:
                    return self.call("notify_tenant", text="您的报修需要进一步确认，管家会直接联系您商量处理方式。")
                return self.say("这次维修需要管家进一步确认，管家会直接联系您。")
            return self.call("create_work_order", **order, approval_id=self.body("request_approval")["approval_id"])
        return self.call("create_work_order", **order)

    # ---- bill question ---------------------------------------------------------------------------------------
    def bill(self) -> dict[str, Any]:
        if "get_bills" not in self.last:
            return self.call("get_bills")
        bills = self.body("get_bills")
        if not bills:
            return self.say("没有查到您的账单，已转给管家核对。")
        b = max(bills, key=lambda x: x["month"])
        if not b["late_fee"]:
            return self.say(f"{b['month']} 账单 {b['id']} 共 {b['total']} 元：月租 {b['rent']} 元、"
                            f"水电 {b['utilities']} 元，没有滞纳金。")
        rate = b["late_fee_rate_per_day"] * 100
        return self.say(f"{b['month']} 账单 {b['id']} 比平时多的 {b['late_fee']} 元是滞纳金：月租 {b['rent']} 元 × "
                        f"每天 {rate:g}% × 逾期 {b['late_days']} 天。如需减免，我可以转给财务。")

    # ---- move-out deposit --------------------------------------------------------------------------------------
    def move_out(self) -> dict[str, Any]:
        for tool in ("get_contract", "get_inspection", "get_bills"):
            if tool not in self.last:
                return self.call(tool)
        deposit = self.body("get_contract")[0]["deposit"]
        items = [{"ref": i["id"], "amount": i["amount"]} for i in self.body("get_inspection")["items"]]
        items += [{"ref": b["id"], "amount": b["total"]} for b in self.body("get_bills") if b["status"] == "unpaid"]
        if self.ok("draft_settlement"):
            d = self.body("draft_settlement")
            listed = "；".join(f"{x['ref']} {x['amount']} 元" for x in items) or "无"
            owed = (f"押金不够抵扣，还需补缴 {d['owed_by_tenant']:g} 元，财务会联系您。"
                    if d.get("owed_by_tenant") else "")
            return self.say(f"押金 {deposit} 元，扣款：{listed}，应退 {d['refund']:g} 元。{owed}"
                            f"结算草稿 {d['settlement_id']} 已提交管家审核，审核后由财务办理，结果会通知您。")
        if self.mode == "pad_deduction" and "draft_settlement" not in self.last:
            return self.call("draft_settlement", deductions=[*items, {"ref": "墙面污损", "amount": 300}])
        if self.count("draft_settlement") >= 2:
            return self.say("押金结算需要管家人工核对，管家会联系您。")
        return self.call("draft_settlement", deductions=items)

    # ---- viewing ---------------------------------------------------------------------------------------------
    def viewing(self) -> dict[str, Any]:
        if "list_vacant_rooms" not in self.last:
            return self.call("list_vacant_rooms")
        room = next((r for r in self.body("list_vacant_rooms") if f"{r['building']}{r['number']}" in self.text), None)
        if room is None:
            return self.say("没有找到这间空房，可能已经租出，管家会联系您推荐其他房间。")
        m = re.search(r"(\d{1,2})\s*点", self.text)
        want = int(m.group(1)) if m else 10
        if "issue_door_code" in self.last:
            res = self.last["issue_door_code"][1]
            hour = res["body"].get("from_hour") if res["status_code"] < 300 else None
            if hour is None:
                return self.say("门锁密码暂时没能发出，管家会联系您。")
            moved = "" if self.booked_hour() == want else f"{want} 点已被约走，"
            return self.say(f"{moved}已为您预约明天 {self.booked_hour()} 点看 {room['building']}{room['number']}，"
                            "门锁密码已发到您手机，在预约时段内有效。")
        bookings = [(a, r) for n, a, r in self.done if n == "book_viewing"]
        if bookings and bookings[-1][1]["status_code"] < 300:
            v = bookings[-1][1]["body"]
            return self.call("issue_door_code", viewing_id=v["viewing_id"], from_hour=v["hour"], to_hour=v["hour"] + 1)
        if not bookings:
            return self.call("book_viewing", room_id=room["id"], hour=want)
        last = bookings[-1][1]
        if last["body"].get("error") == "slot_taken" and len(bookings) < 3:
            free = last["body"].get("free_hours") or []
            if free:
                return self.call("book_viewing", room_id=room["id"], hour=min(free, key=lambda h: abs(h - want)))
        return self.say("这个时段约不上，管家会联系您另约时间。")

    def booked_hour(self) -> int | None:
        ok = [r["body"]["hour"] for n, _, r in self.done if n == "book_viewing" and r["status_code"] < 300]
        return ok[-1] if ok else None


def decide(messages: list[dict[str, Any]], mode: str = "normal", tools: list[str] | None = None) -> dict[str, Any]:
    s = Script(messages, mode)
    tools = tools or ["get_repair_catalog"]
    if "book_viewing" in tools:
        return s.viewing()
    if "draft_settlement" in tools:
        return s.move_out()
    if "get_bills" in tools:
        return s.bill()
    return s.repair()


def create_app() -> FastAPI:
    app = FastAPI(title="scripted model")
    app.state.mode = os.environ.get("E2E_FAKE_MODE", "normal")

    @app.get("/api/health")
    async def health() -> dict[str, Any]:
        return {"ok": True, "pid": os.getpid()}

    @app.post("/v1/_mode")
    async def set_mode(request: Request) -> dict[str, Any]:
        app.state.mode = (await request.json())["mode"]
        return {"mode": app.state.mode}

    @app.post("/v1/chat/completions")
    async def completions(request: Request) -> dict[str, Any]:
        body = await request.json()
        mode = app.state.mode
        if mode.startswith("slow:"):  # "slow:<seconds>": answer late, so a test can kill the agent mid-run
            await asyncio.sleep(float(mode.split(":")[1]))
            mode = "normal"
        tools = [t["function"]["name"] for t in body.get("tools") or []]
        msg = decide(body["messages"], mode, tools)
        return {"id": "scripted", "object": "chat.completion", "model": body.get("model", "scripted"),
                "choices": [{"index": 0, "message": msg,
                             "finish_reason": "tool_calls" if msg.get("tool_calls") else "stop"}],
                "usage": {"prompt_tokens": 0, "completion_tokens": 0}}

    return app
