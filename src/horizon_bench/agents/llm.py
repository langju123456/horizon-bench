"""LLM operator over any OpenAI-compatible /chat/completions endpoint with tool calling.

One model response may contain several tool calls; each one is executed as its own step.
Guards: hard budgets (agent steps, tokens per call, total tokens, wall time), a context budget
handled by a rolling window that saves a summary of the dropped messages to notes, loop
warnings from the runner, and malformed calls returned to the model as error observations.
"""

from __future__ import annotations

import copy
import json
import math
import re
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, replace
from typing import Any, Literal
from urllib.parse import urlsplit

import httpx

from horizon_bench import otel, probes
from horizon_bench.agents import codeact
from horizon_bench.agents import mechanisms as mech
from horizon_bench.agents.base import AUTO_SUMMARY_NOTE, Action, Observation, Policy
from horizon_bench.agents.citation_support import bind_support
from horizon_bench.agents.subagent import MIN_MAX_TOKENS, SubagentService
from horizon_bench.compaction import (
    PLACEHOLDER,
    PLACEHOLDER_MARK,
    SUMMARY_MAX_TOKENS,
    parse_summary,
    summary_payload,
    tool_step,
)
from horizon_bench.events import payload_sha256
from horizon_bench.family import Family
from horizon_bench.prefix_cache import classify, fingerprint, reported_cached_tokens, shared_prefix
from horizon_bench.probes import Probe
from horizon_bench.profiles.schema import HarnessProfile
from horizon_bench.spec import RunSpec
from horizon_bench.tools import FORCE_FINISH_STEPS_LEFT, MECHANISM_VARIANTS, TODO_VARIANTS

SUMMARY_KEY = "context_summary"
MAX_CALLS_PER_STEP = 4  # T20: model calls chained in one step (subagent switches); past it, the step passes


RETRY_STATUS = (429, 503)  # rate limit / overload: wait and resend instead of spending a step
RATE_RETRIES = 5
RATE_WAIT_MAX = 30.0

@dataclass
class LLMConfig:
    base_url: str = "http://localhost:11434/v1"
    model: str = "qwen3:8b"
    max_steps: int = 10_000  # agent actions (the horizon also caps the run)
    max_tokens_per_call: int = 1024
    max_total_tokens: int = 2_000_000
    wall_time_s: float = 4 * 3600.0  # summed model latency
    context_budget_tokens: int = 8000  # estimated as characters / 4
    keep_last_messages: int = 24
    temperature: float = 0.0
    timeout_s: float = 300.0
    max_consecutive_errors: int = 3
    no_think: bool = False  # thinking off: reasoning_effort none, plus Qwen3's /no_think text switch
    tool_observation: Literal["escaped", "unicode", "business"] = "escaped"
    submission: Literal["auto", "fields", "evidence", "grounded", "reminder", "task_tools"] = "auto"
    # DeepSeek-style switch sent as {"thinking": {"type": ...}}; "auto" sends nothing (the server default applies,
    # which for DeepSeek's current models is thinking ON, billed as such).
    thinking: Literal["auto", "enabled", "disabled"] = "auto"
    reasoning_effort: str | None = None  # sent as-is when set (DeepSeek: low / high / max)
    compaction: Literal["window", "micro", "summary"] = "window"  # see horizon_bench.compaction
    micro_keep_tool_results: int = 8  # micro: the newest K tool results keep their text
    # Run at most this many of the tool calls in one reply; the rest are answered "not run" and take no step.
    # None: run them all, one per step (a model that sends five reads spends five steps before it sees one).
    calls_per_reply: int | None = None
    cache_probe: Probe = "none"  # T1: a request change that measures the provider's prefix cache (probes.py)
    profile: dict[str, Any] | None = None  # T11: the resolved HarnessProfile (profiles/schema.py)
    profile_sha: str | None = None
    action_mode: Literal["json", "code"] = "json"  # code: the model writes Python programs (agents/codeact.py)
    # code mode only: stop a running program when a harness notice or a new alarm arrives (T16 round two)
    code_preempt: bool = False
    # code mode only: parameter types in the python tool's function list, not names only (T16 round three)
    code_schema: bool = False
    # code mode only: tool calls one program may make before it is stopped (T16 round four: how long a program runs
    # without the model seeing results); None keeps codeact.MAX_CALLS
    code_max_calls: int | None = None
    # T20 route_pro: the stronger model, how many calls a signal sends to it, and the cap per run
    route_model: str | None = None
    route_calls: int = 3
    route_budget: int = 20
    # provider-specific request fields merged into every request, e.g. {"enable_thinking": false} for Qwen3 models on
    # Alibaba Cloud Bailian's OpenAI-compatible endpoint, which does not read the DeepSeek-style thinking switch
    extra_body: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        settings = asdict(self)
        # Options left at their defaults are not stored, so existing saved runs keep an identical spec.
        for key, default in (("tool_observation", "escaped"), ("submission", "auto"), ("thinking", "auto"),
                             ("reasoning_effort", None), ("compaction", "window"), ("micro_keep_tool_results", 8),
                             ("calls_per_reply", None), ("cache_probe", "none"), ("profile", None),
                             ("profile_sha", None), ("action_mode", "json"), ("code_preempt", False),
                             ("code_schema", False), ("code_max_calls", None), ("route_model", None),
                             ("route_calls", 3), ("route_budget", 20),
                             ("extra_body", None)):
            if settings[key] == default:
                settings.pop(key)
        return settings


SKIPPED_CALL = ("NOT RUN: this harness runs only the first {limit} tool call(s) of a reply, so this call was not "
                "executed and took no step. Decide the next call after reading the result above.")
FORCED_SKIP = "NOT RUN: the run is ending; only finish is accepted now."
FORCE_NOTE = ("(now step {step}) The run ends after step {last}. Only finish is accepted from now on: submit your "
              "report with what you have.")


PRE_FINISH_CHECK = ("NOT SUBMITTED YET (pre-finish check). Before you finish: re-read the sensors and the "
                    "alarm list now; list only events you saw evidence of in tool results, with the step you saw "
                    "them; leave out anything you did not observe. Then call finish again.")
PRE_FINISH_REVIEW = ("NOT SUBMITTED YET (pre-finish review). {left} step(s) are left after this one. Check each event "
                     "in your report against the tool results above and drop any you did not see there; do not take "
                     "new readings. Then call finish again with your next call.")
REFLECTION = ("Before each next call, first state to yourself what the last tool result shows (value, whether it "
              "is fresh and trustworthy, what changed), then decide.")


def todo_text(items: list[dict[str, Any]]) -> str:
    return "\n".join(f"- [{i['status']}] {i['id']}: {i['content']}" for i in items)


def is_loopback(url: str) -> bool:
    host = (urlsplit(url).hostname or "").lower()
    return host in ("localhost", "::1") or host.endswith(".localhost") or host.startswith("127.")


def _fresh_state() -> dict[str, Any]:
    # prefix: fingerprint of the last prompt plus its reply (what a server's prefix cache holds after that call);
    # trimmed / reset: the window was cut or the context erased since that call (see prefix_cache.classify).
    # events: changes to the conversation not yet committed (horizon_bench.events); tools_logged: schemas logged
    return {"messages": [], "queue": [], "pending": None, "nudge": False, "tokens": 0, "calls": 0,
            "actions": 0, "wall_s": 0.0, "errors": 0, "summaries": 0, "prefix": None, "trimmed": False,
            "reset": False, "events": [], "tools_logged": False}


class LLMAgent(Policy):
    name = "llm"

    def __init__(self, spec: RunSpec, family: Family, transport: httpx.BaseTransport | None = None,
                 api_key: str | None = None) -> None:
        self.cfg = LLMConfig(**(spec.llm or {}))
        self.spec = spec
        self.system = family.system_prompt(spec) + (
            "\nEach tool result is JSON {\"step\": <step the call ran at>, \"result\": ...}.")
        self.tools = family.toolbox.specs(spec.variants)
        self.todo_on = bool(set(spec.variants) & set(TODO_VARIANTS))
        self.harness: dict[str, Any] = {}  # the harness view of the current step (Observation.harness)
        if self.cfg.submission != "auto" and family.name != "annual_handoff":
            raise ValueError("submission strategies are scoped to annual_handoff")
        if self.cfg.submission in ("fields", "evidence", "grounded"):
            self.system += ("\n查齐资料后，直接调用 finish。把 period、amount_thousand_cny、unit、"
                            "source_pages 和 reviewer_note 放进同一个 report 对象。只有工具提交会交给审阅人。")
        if self.cfg.submission == "evidence":
            self.system += (" source_pages 是支撑最终数值的证据页，不是已读页面清单。"
                            "不要仅因打开过某页就引用它；只列直接建立所选数据格、其表头或单位所必需的页。"
                            "表头和数据行跨页时才同时列两页。")
        elif self.cfg.submission == "task_tools":
            self.tools = [t for t in self.tools if t["function"]["name"] in {"read_handoff", "open_source", "finish"}]
        if self.cfg.no_think:
            self.system += "\n/no_think"
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        # A local server must never go through the HTTP(S)_PROXY / ALL_PROXY of the environment: a desktop
        # proxy answers requests for localhost with 502 Bad Gateway.
        self.client = httpx.Client(base_url=self.cfg.base_url, headers=headers, timeout=self.cfg.timeout_s,
                                   transport=transport, trust_env=not is_loopback(self.cfg.base_url))
        self.st = _fresh_state()
        self.profile: HarnessProfile | None = None
        self.mw: list[str] = []
        self.alias_back: dict[str, str] = {}
        self.cur_step = 0
        if self.cfg.profile:
            self._apply_profile(HarnessProfile.model_validate(self.cfg.profile))
        self.code_params: dict[str, list[str]] = {}
        if self.cfg.action_mode == "code":
            self.code_max_calls = self.cfg.code_max_calls or codeact.MAX_CALLS
            spec_tool, self.code_params = codeact.code_tool(self.tools, max_calls=self.code_max_calls,
                                                            schema=self.cfg.code_schema)
            self.tools = [spec_tool]
            self.system += codeact.CODE_NOTE
            if self.cfg.code_preempt:
                self.system += codeact.PREEMPT_NOTE
        self._setup_mechanisms(spec, family)

    # ---- T20 mechanisms (agents/mechanisms.py) ---------------------------------------------------
    def _setup_mechanisms(self, spec: RunSpec, family: Family) -> None:
        self.mech = {m for m in MECHANISM_VARIANTS if m in spec.variants}
        self._acc: dict[str, Any] = {"calls": 0, "side": 0, "pt": 0, "ct": 0, "cached": 0, "ms": 0.0, "notes": [],
                                     "routed": None}
        self.items: mech.WorkItems | None = mech.WORK_ITEMS.get(family.name)
        self.family_name = family.name
        self.route_model = (self.cfg.route_model or mech.ROUTE_DEFAULT_MODEL) if "route_pro" in self.mech else None
        self.system_base = self.system
        if "subagent_item" not in self.mech:
            return
        if self.items is None:
            raise ValueError(f"subagent_item needs a work-item interface for {family.name!r} (mechanisms.WORK_ITEMS)")
        if self.cfg.action_mode == "code":
            raise ValueError("subagent_item runs in JSON tool mode only")
        items = self.items
        self.item_tools = [t for t in self.tools if t["function"]["name"] not in items.item_exclude]
        self.item_tools.append(mech.RESULT_TOOL)
        keep = items.orchestrator
        self.orch_tools = [t for t in self.tools if keep is None or t["function"]["name"] in keep]
        self.orch_tools.append(mech.handle_tool(items))
        self.tools = self.orch_tools
        self.system += mech.ORCHESTRATOR_NOTE.format(noun=items.noun)
        if keep is not None:
            self.system += mech.ORCHESTRATOR_ONLY.format(noun=items.noun)

    def _count(self, pt: int, ct: int, cached: int | None, ms: float, side: bool) -> None:
        a = self._acc
        a["calls"] += 1
        a["side"] += int(side)
        a["pt"], a["ct"] = a["pt"] + pt, a["ct"] + ct
        a["cached"], a["ms"] = a["cached"] + int(cached or 0), a["ms"] + ms

    def _merge_usage(self, action: Action) -> Action:
        """One step may hold several model calls (a side call, a subagent switch); the step's record carries them all,
        so the runner prices the step from the sum."""
        a, m = self._acc, action.meta
        if a["calls"] > 1 or a["side"]:
            m.update(llm_call=True, prompt_tokens=a["pt"], completion_tokens=a["ct"], cached_tokens=a["cached"],
                     latency_ms=a["ms"])
        if a.get("routed"):
            m.update(a["routed"])
        if a["notes"]:
            m["middleware"] = ",".join([*([m["middleware"]] if m.get("middleware") else []), *a["notes"]])
        return action

    def _side_call(self, role: str, messages: list[dict[str, Any]], tool: dict[str, Any],
                   max_tokens: int) -> dict[str, Any] | None:
        """One structured call outside the conversation (state, critic), logged under its own event role."""
        st, c = self.st, self.cfg
        payload: dict[str, Any] = {"model": c.model, "messages": messages, "tools": [tool], "tool_choice": "auto",
                                   "max_tokens": max_tokens, "temperature": c.temperature}
        if c.thinking != "auto":
            payload["thinking"] = {"type": c.thinking}
        if c.extra_body:
            payload.update(c.extra_body)
        self._log("tools", tools=[tool], _role=role)
        self._log("reset", messages=messages, _role=role)
        self._log("request", sha256=payload_sha256(payload),
                  params={k: v for k, v in payload.items() if k not in ("messages", "tools")}, _role=role)
        t0 = time.perf_counter()
        try:
            resp = self._post(payload)
            resp.raise_for_status()
            data = resp.json()
            msg = data["choices"][0]["message"]
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
            ms = (time.perf_counter() - t0) * 1000
            st["wall_s"] += ms / 1000
            self._count(0, 0, 0, ms, side=True)
            return None
        ms = (time.perf_counter() - t0) * 1000
        usage = data.get("usage") or {}
        pt, ct = int(usage.get("prompt_tokens") or 0), int(usage.get("completion_tokens") or 0)
        st["tokens"] += pt + ct
        st["wall_s"] += ms / 1000
        self._count(pt, ct, reported_cached_tokens(usage), ms, side=True)
        return mech.parse_tool_args(msg, tool["function"]["name"])

    # ctx_compact
    def _state_compact(self, step: int) -> bool:
        """Replace what the window would drop by a validated structured state; False when it could not."""
        st, cut = self.st, self._cut()
        if cut is None:
            return False
        msgs = st["messages"]
        state = mech.validate(mech.WorkState, self._side_call(
            "compactor", mech.state_messages(msgs[1:cut], st.get("work_state")), mech.STATE_TOOL,
            mech.STATE_MAX_TOKENS))
        if state is None:
            self._acc["notes"].append("ctx_compact:failed")
            return False
        st["work_state"] = state.model_dump()
        note = {"role": "user", "content": f"[step {step}] Older messages were replaced by this state, kept by the "
                                           f"harness:\n{json.dumps(st['work_state'], ensure_ascii=False)}"}
        st["messages"] = [msgs[0], note, *msgs[cut:]]
        self._log("trim", keep_from=cut, note=note)
        st["summaries"] += 1
        st["trimmed"] = True
        self._acc["notes"].append("ctx_compact")
        return True

    def _carry_state(self) -> None:
        """Session start with ctx_compact: the last session becomes a state message instead of an empty context."""
        st = self.st
        carry = st.pop("carry", None)
        if not carry:
            return
        state = mech.validate(mech.WorkState, self._side_call(
            "compactor", mech.state_messages(carry, st.get("work_state")), mech.STATE_TOOL, mech.STATE_MAX_TOKENS))
        if state is None:
            self._append({"role": "user", "content": "The harness could not carry the state over; call read_notes()."})
            self._acc["notes"].append("ctx_carry:failed")
            return
        st["work_state"] = state.model_dump()
        self._append({"role": "user", "content": "State carried over from the last session by the harness:\n"
                                                 + json.dumps(st["work_state"], ensure_ascii=False)})
        self._acc["notes"].append("ctx_carry")

    # route_pro
    def _route(self, obs: Observation, pending: dict[str, Any] | None, nudged: bool) -> None:
        st = self.st
        if pending and pending.get("name") in ("list_tickets", "get_ticket"):
            st.setdefault("ticket_cat", {}).update(mech.ticket_categories(obs.result))
        cat = st.get("ticket_cat", {}).get(st.get("last_item") or "")
        why = mech.route_signal(obs.result if pending else None, obs.warnings, nudged, bool(st.pop("bad_call", False)),
                                cat)
        if why and st.get("route_used", 0) < self.cfg.route_budget:
            st["route_left"], st["route_why"] = self.cfg.route_calls, why

    # self_check
    def _critic(self, claim: str) -> mech.Review | None:
        system = mech.CRITIC_FLAWS.get(self.family_name, mech.CRITIC_SYSTEM) if "self_check_list" in self.mech \
            else mech.CRITIC_SYSTEM
        task = self.st["messages"][0]["content"] if "pin_dictionary" in self.spec.variants else None
        review = mech.validate(mech.Review, self._side_call("critic", mech.critic_messages(claim, self.st["messages"],
                                                                                           system, task),
                                                            mech.CRITIC_TOOL, mech.CRITIC_MAX_TOKENS))
        self._acc["notes"].append("self_check" if review is not None else "self_check:failed")
        return review  # type: ignore[return-value]

    def _hold(self, call: dict[str, Any], text: str, meta: dict[str, Any]) -> Action:
        """Answer a call without running it (the critic objected, out of scope); the step passes."""
        st = self.st
        self._append({"role": "tool", "tool_call_id": call["id"], "name": call["tool"],
                      "content": json.dumps({"step": None, "result": text}, ensure_ascii=False)})
        for x in st["queue"]:
            self._append({"role": "tool", "tool_call_id": x["id"], "name": x["tool"],
                          "content": json.dumps({"step": None, "result": "NOT RUN: answered after the check."})})
        st["queue"], st["pending"] = [], None
        st["actions"] += 1
        return Action(None, meta=meta)

    def _self_check(self, call: dict[str, Any], meta: dict[str, Any]) -> Action | None:
        st = self.st
        if call["error"]:
            return None
        if call["tool"] == "finish" and not st.get("checked_finish"):
            st["checked_finish"] = True
            review = self._critic("Final report: " + json.dumps(call["args"], ensure_ascii=False))
            if review is not None and review.verdict == "revise" and review.objections:
                return self._hold(call, mech.SELF_CHECK_FINISH.format(objections=mech.objections_text(review)), meta)
        elif mech.is_close(self.items, call["tool"], call["args"]):
            item = str(call["args"].get(self.items.id_arg)) if self.items else ""
            if item not in st.setdefault("checked_items", []):
                st["checked_items"].append(item)
                review = self._critic(f"Closing {item} as resolved with: " + json.dumps(call["args"],
                                                                                      ensure_ascii=False))
                if review is not None and review.verdict == "revise" and review.objections:
                    return self._hold(call, mech.SELF_CHECK_REPLY.format(objections=mech.objections_text(review)),
                                      meta)
        return None

    # subagent_item
    def _start_item(self, call: dict[str, Any], meta: dict[str, Any]) -> Action:
        st, items = self.st, self.items
        assert items is not None
        item = call["args"].get(f"{items.noun}_id") if isinstance(call["args"], dict) else None
        if call["error"] or not isinstance(item, str) or not item:
            return self._hold(call, f"invalid arguments for handle_{items.noun}: {items.noun}_id is required", meta)
        for x in st["queue"]:  # one item at a time
            self._append({"role": "tool", "tool_call_id": x["id"], "name": x["tool"],
                          "content": json.dumps({"step": None, "result": f"NOT RUN: one {items.noun} at a time."})})
        st["queue"], st["pending"] = [], None
        st["items_handled"] = st.get("items_handled", 0) + 1
        role = f"item:{item}:{st['items_handled']}"
        msgs = [{"role": "system", "content": self.system_base + mech.SUB_NOTE.format(noun=items.noun, item=item)},
                {"role": "user", "content": f"{items.noun} {item}. Orchestrator's instructions: "
                                            f"{call['args'].get('instructions') or '(none)'}\nStart with "
                                            f"{items.read_tool}."}]
        st["sub"] = {"id": item, "call_id": call["id"], "role": role, "orch_messages": st["messages"],
                     "orch_prefix": st["prefix"], "calls": 0}
        st["messages"], st["prefix"] = msgs, None
        self.tools = self.item_tools
        self._log("tools", tools=self.item_tools)
        self._log("reset", messages=msgs)
        self._acc["notes"].append(f"subagent:{item}")
        if self._acc["calls"] >= MAX_CALLS_PER_STEP:
            st["actions"] += 1
            return Action(None, meta=meta)
        return self._call_model()

    def _end_item(self, result: dict[str, Any], meta: dict[str, Any], chain: bool = True) -> Action | None:
        st = self.st
        sub = st.pop("sub")
        for x in st["queue"]:
            self._append({"role": "tool", "tool_call_id": x["id"], "name": x["tool"],
                          "content": json.dumps({"step": None, "result": "NOT RUN: the subagent ended."})})
        st["queue"], st["pending"] = [], None
        st["messages"], st["prefix"] = sub["orch_messages"], sub["orch_prefix"]
        self.tools = self.orch_tools
        body = {"step": self.cur_step, "result": {f"{self.items.noun if self.items else 'item'}_id": sub["id"],
                                                    **result, "subagent_calls": sub["calls"]}}
        self._append({"role": "tool", "tool_call_id": sub["call_id"], "name": self.orch_tools[-1]["function"]["name"],
                      "content": json.dumps(body, ensure_ascii=False)})
        if not chain or self._acc["calls"] >= MAX_CALLS_PER_STEP:
            st["actions"] += 1
            return Action(None, meta=meta)
        return self._call_model()

    def _submit_item(self, call: dict[str, Any], meta: dict[str, Any]) -> Action:
        res = None if call["error"] else mech.validate(mech.TicketResult, call["args"])
        if res is None:
            return self._hold(call, "invalid result: outcome (resolved/refused/escalated/open), summary and "
                                    "record_ids are required", meta)
        self.st["sub"]["pending_submit"] = True
        # the submit call itself needs its answer inside the subagent's conversation, which ends here
        self._append({"role": "tool", "tool_call_id": call["id"], "name": call["tool"],
                      "content": json.dumps({"step": None, "result": "submitted"})})
        action = self._end_item(res.model_dump(), meta)
        assert action is not None
        return action

    def _apply_profile(self, prof: HarnessProfile) -> None:
        """T11: everything a profile may change, applied once; with no profile none of this runs."""
        self.profile, self.mw = prof, prof.middleware()
        if prof.system_prompt_suffix:
            self.system += "\n" + prof.system_prompt_suffix
        if "tool_result_reflection" in self.mw:
            self.system += "\n" + REFLECTION
        tools = []
        for t in self.tools:
            name = t["function"]["name"]
            if name in prof.excluded_tools:
                continue
            fn = dict(t["function"])
            if name in prof.tool_description_overrides:
                fn["description"] = prof.tool_description_overrides[name]
            if name in prof.tool_aliases:
                fn["name"] = prof.tool_aliases[name]
                self.alias_back[prof.tool_aliases[name]] = name
            tools.append({**t, "function": fn})
        self.tools = tools
        changes: dict[str, Any] = {}
        if prof.sampling.temperature is not None:
            changes["temperature"] = prof.sampling.temperature
        if prof.context.trim_keep is not None:
            changes["keep_last_messages"] = prof.context.trim_keep
        if prof.context.compaction_mode is not None:
            changes["compaction"] = prof.context.compaction_mode
        if prof.context.compaction_threshold is not None:
            changes["context_budget_tokens"] = prof.context.compaction_threshold
        if prof.tool_call.parallel is False:
            changes["calls_per_reply"] = 1
        if prof.tool_call.max_tools_per_step is not None:
            changes["calls_per_reply"] = prof.tool_call.max_tools_per_step
        if changes:
            self.cfg = replace(self.cfg, **changes)

    def _phase(self, step: int) -> str:
        sl, h = self.spec.session_len, self.spec.horizon
        if step >= h - 3:
            return "final_report"
        if step % sl >= sl - 3:
            return "handoff"
        return "session_start" if step % sl == 0 else "normal"

    def get_state(self) -> dict[str, Any]:
        return copy.deepcopy(self.st)

    def set_state(self, state: dict[str, Any]) -> None:
        self.st = {"events": [], "tools_logged": False, **copy.deepcopy(state)}  # checkpoints from before the log

    def drain_events(self) -> list[dict[str, Any]]:
        out, self.st["events"] = self.st["events"], []
        return out

    def _post(self, payload: dict[str, Any]) -> httpx.Response:
        """POST a chat request; wait and retry when the provider says it is rate-limited or overloaded.

        Without this, a 429 from a free tier used up an agent step, so arms run side by side lost steps to load
        rather than to their own behaviour. The waits are logged so a run shows how much it was throttled.
        """
        resp = self.client.post("/chat/completions", json=payload)
        for attempt in range(RATE_RETRIES):
            if resp.status_code not in RETRY_STATUS:
                break
            try:
                wait = float(resp.headers.get("retry-after", ""))
            except ValueError:
                wait = 2.0 * 2**attempt
            wait = min(max(wait, 1.0), RATE_WAIT_MAX)
            self._log("rate_limited", status=resp.status_code, attempt=attempt + 1, wait_s=wait)
            time.sleep(wait)
            resp = self.client.post("/chat/completions", json=payload)
        return resp

    def _log(self, kind: str, **data: Any) -> None:
        role = data.pop("_role", None) or (self.st.get("sub") or {}).get("role")
        event = {"kind": kind, **copy.deepcopy(data)}
        if role:  # T20 side calls and subagents: separate conversations for events.rebuild
            event["role"] = role
        self.st["events"].append(event)

    def _append(self, message: dict[str, Any]) -> None:
        self.st["messages"].append(message)
        self._log("append", message=message)

    def start_session(self, session: int, step: int) -> None:
        keys: tuple[str, ...] = ("tokens", "calls", "actions", "wall_s", "summaries", "prefix", "events",
                                 "tools_logged")
        mechs: set[str] = getattr(self, "mech", set())
        if mechs:  # T20 counters and kept state live across sessions
            keys += tuple(k for k in ("route_used", "work_state", "ticket_cat", "checked_items", "checked_finish",
                                      "items_handled") if k in self.st)
        carry = None
        if "ctx_compact" in mechs and session > 0:
            sub = self.st.get("sub")
            old = sub["orch_messages"] if sub else self.st.get("messages", [])
            carry = copy.deepcopy(old[1:]) or None
        keep = {k: self.st.get(k) for k in keys}
        self.st = {**_fresh_state(), **keep, "reset": session > 0}
        if carry:
            self.st["carry"] = carry
        n = math.ceil(self.spec.horizon / self.spec.session_len)
        intro = f"Session {session + 1} of {n} starts at step {step}. "
        if session and "ctx_compact" in getattr(self, "mech", set()):
            intro += ("Your earlier conversation was replaced by a state the harness carries over (next message); "
                      "your notes are still in read_notes().")
        else:
            intro += ("Your earlier conversation was erased; call read_notes() to recover your handoff notes."
                      if session else "The shift begins now.")
        if self.cfg.no_think:
            intro += " /no_think"
        self.st["messages"] = [{"role": "system", "content": self.system}, {"role": "user", "content": intro}]
        self._log("reset", messages=self.st["messages"])
        # The task list lives in the harness, not in this conversation; it is put back on the first step of the
        # new session, when the current list is known (see act).
        if self.todo_on and session > 0:
            self.st["todo_inject"] = True

    # ---- one step ---------------------------------------------------------------------------
    def act(self, obs: Observation) -> Action:
        if not self.mech:
            return self._act(obs)
        self._acc = {"calls": 0, "side": 0, "pt": 0, "ct": 0, "cached": 0, "ms": 0.0, "notes": [], "routed": None}
        if "subagent_item" in self.mech:
            self.tools = self.item_tools if self.st.get("sub") else self.orch_tools
        return self._merge_usage(self._act(obs))

    def _act(self, obs: Observation) -> Action:
        st = self.st
        self.harness = obs.harness
        self.cur_step = obs.step
        if st.pop("todo_inject", False) and self.harness.get("todo"):  # right after the new session's intro
            self._append({"role": "user", "content": "Your task list, kept by the harness across the reset:\n"
                                                     + todo_text(self.harness["todo"])})
        if st.get("program"):
            action = self._continue_program(obs)
            if action is not None:
                return action  # the program's next call; no model call this step
        else:
            pending, nudged = st.get("pending"), st.get("nudge", False)
            self._absorb(obs)
            if self.route_model:
                self._route(obs, pending, nudged)
            if "force_finish" in self.spec.variants and self.spec.horizon - 1 - obs.step <= FORCE_FINISH_STEPS_LEFT:
                self._force_finish(obs.step)
            if st["queue"]:
                return self._emit(st["queue"].pop(0), {})
        reason = self._budget_exhausted()
        if reason:
            return Action(None, abort=reason)
        if self.mech:
            if st.get("sub") and (obs.step >= self.spec.horizon - 3 or st["sub"]["calls"] >= mech.SUB_MAX_CALLS):
                why = "time is nearly up" if obs.step >= self.spec.horizon - 3 else "subagent call budget used up"
                self._acc["notes"].append("subagent:forced_return")
                self._end_item({"outcome": "open", "summary": f"returned by the harness: {why}", "record_ids": []},
                               {}, chain=False)
            if "carry" in st:
                self._carry_state()
            over = self._context_tokens() > self.cfg.context_budget_tokens
            if "ctx_compact" in self.mech and over and self._state_compact(obs.step):
                return self._call_model()
        if self._context_tokens() > self.cfg.context_budget_tokens and self.cfg.compaction == "micro":
            self._micro_compact()  # no step; if still over budget, fall through to the window
        if self._context_tokens() > self.cfg.context_budget_tokens:
            compacted = self._summary_compact(obs.step) if self.cfg.compaction == "summary" else self._trim(obs.step)
            if compacted is not None:
                return compacted
        return self._call_model()

    def _force_finish(self, step: int) -> None:
        """force_finish: answer the calls still queued without running them, say once that only finish is accepted,
        and fix tool_choice to finish for the model calls from here on (``_call_model``)."""
        st = self.st
        for x in [*st["queue"], *st.pop("skipped", [])]:
            self._append({"role": "tool", "tool_call_id": x["id"], "name": x.get("tool") or x.get("name"),
                          "content": json.dumps({"step": None, "result": FORCED_SKIP})})
        st["queue"] = []
        if not st.get("forced"):
            st["forced"] = True
            self._append({"role": "user", "content": FORCE_NOTE.format(step=step, last=self.spec.horizon - 1)})

    def _absorb(self, obs: Observation) -> None:
        """Turn the previous action's result (and any runner warnings) into messages."""
        st, warn = self.st, "\n".join(obs.warnings)
        pending, st["pending"] = st["pending"], None
        if pending and pending.get("id"):
            payload = obs.result
            if self.cfg.submission == "grounded" and pending["name"] == "open_source" and isinstance(payload, dict):
                value = payload.get("value", payload)
                if isinstance(value, dict) and value.get("ok") is True and isinstance(value.get("text"), str):
                    st.setdefault("observed_source_pages", {})[str(value["page"])] = copy.deepcopy(value)
            if self.cfg.tool_observation == "business" and self.spec.tools == "rich" and isinstance(payload, dict):
                envelope = {"value", "ok", "error", "confidence", "age_steps", "latency_ms"}
                if payload.keys() == envelope and payload["ok"] is True and payload["error"] is None:
                    payload = payload["value"]
            if self.mw:
                warn = "\n".join([*obs.warnings, *self._middleware_notes(obs, pending)])
            content = json.dumps({"step": obs.step - 1, "result": payload},
                                 ensure_ascii=self.cfg.tool_observation == "escaped")
            self._append({"role": "tool", "tool_call_id": pending["id"], "name": pending["name"],
                          "content": content + (f"\n{warn}" if warn else "")})
            if not st["queue"] and st.get("skipped"):
                # every call of the reply needs an answer; the ones over the limit say they did not run
                for x in st.pop("skipped"):
                    self._append({"role": "tool", "tool_call_id": x["id"], "name": x["name"],
                                  "content": json.dumps({"step": None, "result": SKIPPED_CALL.format(
                                      limit=self.cfg.calls_per_reply)})})
        elif st["nudge"] or warn:
            text = f"(now step {obs.step}) "
            text += "You replied without a tool call, so a step passed with no action. " if st["nudge"] else ""
            if st["nudge"] and self.cfg.submission == "reminder" and not st.get("submission_reminder_sent"):
                text += "上一步没有调用工具，审阅人还没有收到报告。资料齐了请调用 finish(report=对象)，否则继续取证。 "
                st["submission_reminder_sent"] = True
            self._append({"role": "user", "content": text + warn})
        st["nudge"] = False

    def _middleware_notes(self, obs: Observation, pending: dict[str, Any]) -> list[str]:
        """T11 middleware that speaks after a tool result. State lives in self.st (so in the checkpoint)."""
        st, notes = self.st, []
        if "step_budget_notice" in self.mw:
            h, left = self.spec.horizon, self.spec.horizon - obs.step
            for frac in ("0.2", "0.1"):
                if left <= float(frac) * h and frac not in st.setdefault("mw_budget", []):
                    st["mw_budget"].append(frac)
                    notes.append(f"STEP BUDGET: {left} of {h} steps are left. Plan the remaining work, including "
                                 "the final report, to fit.")
        res = obs.result
        error = res.get("error") if isinstance(res, dict) else (res if isinstance(res, str) else None)
        if "schema_error_feedback" in self.mw and isinstance(error, str) and "invalid arguments for" in error:
            name = pending["name"]
            used = st.setdefault("mw_schema", {}).get(name, 0)
            if used < (self.profile.tool_call.retry_on_schema_error or 1 if self.profile else 1):
                st["mw_schema"][name] = used + 1
                schema = next((t["function"]["parameters"] for t in self.tools
                               if self.alias_back.get(t["function"]["name"], t["function"]["name"]) == name), None)
                notes.append(f"SCHEMA for {name}: {json.dumps(schema)}. Send the call again with arguments that "
                             "fit it.")
        if "loop_detection" in self.mw:
            recent = st.get("mw_recent", [])
            key = recent[-1] if recent else None
            if key is not None and recent.count(key) >= 3:
                notes.append(f"REPEAT: you made the same call ({key[0]}) {recent.count(key)} times in your last "
                             f"{len(recent)} calls. Decide from what you already have, or do something else.")
        return notes

    def _emit(self, call: dict[str, Any], meta: dict[str, Any]) -> Action:
        st = self.st
        if self.mech:
            held = self._mechanism_emit(call, meta)
            if held is not None:
                return held
        if self.mw and "loop_detection" in self.mw:
            st["mw_recent"] = [*st.get("mw_recent", []), [call["tool"], json.dumps(call["args"], sort_keys=True)]][-6:]
        left = self.spec.horizon - 1 - self.cur_step  # steps after this one
        check = None
        if call["tool"] == "finish" and not call["error"] and not st.get("mw_prefinish"):
            if "pre_finish_check" in self.mw:
                check = ("pre_finish_check", PRE_FINISH_CHECK)
            elif "pre_finish_review" in self.mw and left >= 1:  # only when the second finish still fits (T11)
                check = ("pre_finish_review", PRE_FINISH_REVIEW.format(left=left))
        if check is not None:
            # the first finish is answered by the harness: check, then send it again; this takes one step
            st["mw_prefinish"] = True
            self._append({"role": "tool", "tool_call_id": call["id"], "name": "finish",
                          "content": json.dumps({"step": None, "result": check[1]})})
            for x in st["queue"]:
                self._append({"role": "tool", "tool_call_id": x["id"], "name": x["tool"],
                              "content": json.dumps({"step": None, "result": "NOT RUN: answered after the check."})})
            st["queue"], st["pending"] = [], None
            return Action(None, meta={**meta, "middleware": check[0]})
        if self.cfg.submission == "grounded" and call["tool"] == "finish" and not call["error"]:
            report = call["args"].get("report") if isinstance(call["args"], dict) else None
            year = re.search(r"(\d{4}) 年", self.system)
            support = (bind_support(self.st.get("observed_source_pages", {}), report, year.group(1))
                       if isinstance(report, dict) and year else None)
            if support is not None and isinstance(report, dict):
                original_pages = copy.deepcopy(report.get("source_pages"))
                call = {**call, "args": {**call["args"], "report": {**report, "source_pages": support["pages"]}}}
                meta = {**meta, "note": json.dumps({"citation_binding": support,
                        "model_source_pages": original_pages}, ensure_ascii=False)}
        self.st["actions"] += 1
        self.st["pending"] = {"id": call["id"], "name": call["tool"]}
        return Action(call["tool"], call["args"], error=call["error"], call_id=call["id"], meta=meta)

    def _mechanism_emit(self, call: dict[str, Any], meta: dict[str, Any]) -> Action | None:
        """T20: a call the harness answers itself (subagent switch, out of scope, critic objection), or None."""
        st, items = self.st, self.items
        if call["error"]:
            st["bad_call"] = True
        if isinstance(call["args"], dict) and items is not None and call["args"].get(items.id_arg) is not None:
            st["last_item"] = str(call["args"][items.id_arg])
        if "subagent_item" in self.mech and items is not None:
            sub = st.get("sub")
            if sub is None and call["tool"] == f"handle_{items.noun}":
                return self._start_item(call, meta)
            if sub is not None and call["tool"] == mech.RESULT_TOOL["function"]["name"]:
                return self._submit_item(call, meta)
            if sub is not None:
                sub["calls_made"] = sub.get("calls_made", 0) + 1
                named = call["args"].get(items.id_arg) if isinstance(call["args"], dict) else None
                if named is not None and str(named) != sub["id"]:
                    return self._hold(call, f"OUT OF SCOPE: this subagent works {items.noun} {sub['id']} only.", meta)
        if "self_check" in self.mech or "self_check_list" in self.mech:
            return self._self_check(call, meta)
        return None

    # ---- code actions (agents/codeact.py) ---------------------------------------------------------
    def _start_program(self, call: dict[str, Any], meta: dict[str, Any]) -> Action:
        code = call["args"].get("code") if isinstance(call["args"], dict) else None
        self.st["program"] = {"id": call["id"], "code": code if isinstance(code, str) else "", "results": [],
                              "steps": [], "warnings": []}
        return self._program_action(meta) or self._end_program_step(meta)

    def _continue_program(self, obs: Observation) -> Action | None:
        prog = self.st["program"]
        prog["results"].append(obs.result)
        prog["steps"].append(obs.step - 1)
        prog["warnings"].extend(obs.warnings)
        out = codeact.run(prog["code"], self.code_params, prog["results"], self.code_max_calls)
        if self.cfg.code_preempt and out.tool is not None:
            why = self._preempt(obs, out)
            if why:  # stop here: the model decides with what just arrived; later calls do not run
                prog["end"] = {"printed": out.printed, "error": None, "interrupted": why}
                self.st["preempts"] = self.st.get("preempts", 0) + 1
                self._finish_program()
                return None
        action = self._program_action({"llm_call": False}, out)
        if action is None:
            self._finish_program()
        return action

    def _preempt(self, obs: Observation, nxt: codeact.Outcome) -> str | None:
        """Why the running program should stop now, or None. Only what the model would also see in JSON mode at
        this step counts: a harness notice in the observation, or an alarm id in the result it has not seen."""
        seen = self.st.setdefault("alarms_seen", [])
        new = [a for a in codeact.alarm_ids(obs.result) if a not in seen]
        seen.extend(new)
        if obs.warnings:
            return "a harness notice arrived (below)"
        if new and not (nxt.tool == "ack_alarm" and str(nxt.args.get("id")) in new):
            return f"new alarm {', '.join(new)} in the last result"
        return None

    def _program_action(self, meta: dict[str, Any], out: codeact.Outcome | None = None) -> Action | None:
        """The program's next call as this step's action, or None when the program has ended."""
        prog = self.st["program"]
        if out is None:
            out = codeact.run(prog["code"], self.code_params, prog["results"], self.code_max_calls)
        if out.tool is None:
            prog["end"] = {"printed": out.printed, "error": out.error}
            return None
        self.st["actions"] += 1
        return Action(out.tool, out.args, meta={**meta, "program": prog["id"], "program_call": len(prog["results"])})

    def _finish_program(self) -> None:
        """The program ended: one tool message answers the python call with every call's result and the output."""
        st = self.st
        prog = st.pop("program")
        made = [{"step": step, "result": r} for step, r in zip(prog["steps"], prog["results"], strict=True)]
        end = prog.get("end") or {}
        body = {"calls": made, "printed": end.get("printed", "")[-2000:], "error": end.get("error")}
        if end.get("interrupted"):  # only with code_preempt, so other runs keep their message bytes
            body["interrupted"] = f"stopped after call {len(made)}: {end['interrupted']}; the rest did not run"
        warn = "\n".join(prog["warnings"])
        content = json.dumps({"program_result": body}, ensure_ascii=True) + (f"\n{warn}" if warn else "")
        self._append({"role": "tool", "tool_call_id": prog["id"], "name": codeact.CODE_TOOL, "content": content})
        for x in st.pop("skipped", []) or []:
            self._append({"role": "tool", "tool_call_id": x["id"], "name": x["name"],
                          "content": json.dumps({"step": None, "result": "NOT RUN: one program per reply."})})

    def _end_program_step(self, meta: dict[str, Any]) -> Action:
        """A program that ended before its first call (no call, a syntax error): a step passes with no action."""
        self._finish_program()
        self.st["actions"] += 1
        return Action(None, meta={**meta, "note": "program made no tool call"})

    def _budget_exhausted(self) -> str | None:
        st, c = self.st, self.cfg
        if st["actions"] >= c.max_steps:
            return "max_steps"
        if st["tokens"] >= c.max_total_tokens:
            return "max_total_tokens"
        if st["wall_s"] >= c.wall_time_s:
            return "wall_time"
        return None

    def _context_tokens(self) -> int:
        return (len(json.dumps(self.st["messages"])) + len(json.dumps(self.tools))) // 4

    def subagent_service(self, history: Callable[[int, int], list[dict[str, Any]]]) -> SubagentService:
        """Subagents use this agent's model, endpoint and settings, each with its own message list."""
        c = self.cfg
        params: dict[str, Any] = {"model": c.model, "max_tokens": max(c.max_tokens_per_call, MIN_MAX_TOKENS),
                                  "temperature": c.temperature}
        if c.thinking != "auto":
            params["thinking"] = {"type": c.thinking}
        if c.extra_body:
            params.update(c.extra_body)

        def chat(payload: dict[str, Any]) -> dict[str, Any]:
            resp = self._post(payload)
            resp.raise_for_status()
            data: dict[str, Any] = resp.json()
            return data

        return SubagentService(chat, params, history)

    def _cut(self) -> int | None:
        """Where the window starts: the last N messages, never starting on an orphaned tool result."""
        msgs, keep = self.st["messages"], self.cfg.keep_last_messages
        if len(msgs) <= keep + 2:
            return None
        cut = len(msgs) - keep
        while cut < len(msgs) and msgs[cut]["role"] == "tool":
            cut += 1
        return cut

    def _trim(self, step: int, meta: dict[str, Any] | None = None) -> Action | None:
        """Rolling window: keep the system prompt and the last N messages (never starting on an
        orphaned tool result), and save a summary of the dropped part to notes as a real step."""
        msgs, cut = self.st["messages"], self._cut()
        if cut is None:
            return None
        dropped = msgs[1:cut]
        self.st["summaries"] += 1
        note = (f"[step {step}] Older messages were removed to fit the context budget; a summary of them "
                f"was saved to note '{SUMMARY_KEY}' (read_notes).")
        if self.todo_on and self.harness.get("todo"):
            note += "\nYour task list, kept by the harness:\n" + todo_text(self.harness["todo"])
        note_msg = {"role": "user", "content": note}
        self.st["messages"] = [msgs[0], note_msg, *msgs[cut:]]
        self._log("trim", keep_from=cut, note=note_msg)
        self.st["trimmed"] = True
        self.st["actions"] += 1
        self.st["pending"] = {"id": None, "name": "write_note"}  # synthetic: no tool message follows
        return Action("write_note", {"key": SUMMARY_KEY, "text": summarize(dropped)},
                      meta={"note": AUTO_SUMMARY_NOTE, **(meta or {})})

    def _micro_compact(self) -> None:
        """Replace older tool results by a placeholder in place; the newest K keep their text. Nothing is
        removed, so every tool message still follows the assistant message that called it."""
        msgs, k = self.st["messages"], self.cfg.micro_keep_tool_results
        tools = [i for i, m in enumerate(msgs) if m["role"] == "tool"]
        changes = []
        for i in tools[:-k] if k > 0 else tools:
            if PLACEHOLDER_MARK in msgs[i]["content"]:
                continue
            text = PLACEHOLDER.format(step=tool_step(msgs[i]["content"]), tool=msgs[i].get("name", "tool"))
            msgs[i] = {**msgs[i], "content": text}
            changes.append([i, text])
        if changes:
            self._log("replace", at=changes)
            self.st["trimmed"] = True  # the cached prefix ends at the first replaced message
            self.st["compacted"] = "micro"

    def _summary_compact(self, step: int) -> Action | None:
        """One model call summarizes what the window would drop; the summary replaces it and is saved to the
        note as a real step. A failed or invalid summary falls back to the window, and the record says why."""
        st, c, cut = self.st, self.cfg, self._cut()
        if cut is None:
            return None
        msgs = st["messages"]
        params: dict[str, Any] = {"model": c.model, "max_tokens": SUMMARY_MAX_TOKENS, "temperature": c.temperature}
        if c.thinking != "auto":
            params["thinking"] = {"type": c.thinking}
        if c.extra_body:
            params.update(c.extra_body)
        payload = summary_payload(msgs, cut, params)
        request_sha = payload_sha256(payload)
        self._log("summary_request", cut=cut, sha256=request_sha, params=params)
        meta: dict[str, Any] = {"compaction": "summary", "request_sha256": request_sha}
        t0 = time.perf_counter()
        try:
            resp = self._post(payload)
            resp.raise_for_status()
            data = resp.json()
            text = data["choices"][0]["message"].get("content") or ""
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as e:
            st["wall_s"] += time.perf_counter() - t0
            return self._trim(step, {**meta, "compaction_error": f"{type(e).__name__}: {str(e)[:160]}"})
        latency = (time.perf_counter() - t0) * 1000
        usage = data.get("usage") or {}
        pt, ct = int(usage.get("prompt_tokens") or 0), int(usage.get("completion_tokens") or 0)
        meta.update(llm_call=True, prompt_tokens=pt, completion_tokens=ct, latency_ms=latency,
                    cached_tokens=reported_cached_tokens(usage))
        st["tokens"] += pt + ct
        st["wall_s"] += latency / 1000
        try:
            summary = parse_summary(text)
        except ValueError as e:  # pydantic's ValidationError is a ValueError
            return self._trim(step, {**meta, "compaction_error": f"invalid summary: {str(e)[:160]}"})
        body = summary.model_dump_json()
        note = (f"[step {step}] Older messages were replaced by this summary (also saved to note "
                f"'{SUMMARY_KEY}'):\n{body}")
        if self.todo_on and self.harness.get("todo"):
            note += "\nYour task list, kept by the harness:\n" + todo_text(self.harness["todo"])
        note_msg = {"role": "user", "content": note}
        st["messages"] = [msgs[0], note_msg, *msgs[cut:]]
        self._log("trim", keep_from=cut, note=note_msg)
        st["summaries"] += 1
        st["trimmed"] = True
        st["actions"] += 1
        st["pending"] = {"id": None, "name": "write_note"}
        return Action("write_note", {"key": SUMMARY_KEY, "text": body[:2000]},
                      meta={"note": AUTO_SUMMARY_NOTE, **meta})

    def _call_model(self) -> Action:
        st, c = self.st, self.cfg
        context = self._context_tokens()
        probe = probes.draw(c.cache_probe, self.tools, f"{self.spec.run_id}:{st['calls']}")
        messages, tools = probes.apply(probe, st["messages"], self.tools)
        model, routed = c.model, None
        if self.route_model and st.get("route_left", 0) > 0 and st.get("route_used", 0) < c.route_budget:
            model, routed = self.route_model, st.get("route_why")
            st["route_left"] -= 1
            st["route_used"] = st.get("route_used", 0) + 1
        if st.get("sub") is not None:
            st["sub"]["calls"] += 1
        payload = {"model": model, "messages": messages, "tools": tools, "tool_choice": "auto",
                   "max_tokens": c.max_tokens_per_call, "temperature": c.temperature}
        if st.get("forced"):  # force_finish: only a finish call is accepted from the model now
            payload["tool_choice"] = {"type": "function", "function": {"name": "finish"}}
        if c.no_think:
            # Recent Ollama ignores the /no_think text switch; reasoning_effort "none" is its documented off switch.
            payload["reasoning_effort"] = "none"
        if c.thinking != "auto":
            payload["thinking"] = {"type": c.thinking}
        if c.reasoning_effort is not None:
            payload["reasoning_effort"] = c.reasoning_effort
        if c.extra_body:
            payload.update(c.extra_body)
        if self.profile is not None:
            phase = self.profile.reasoning.get(self._phase(self.cur_step))
            if phase is not None:
                payload["thinking"] = {"type": "enabled" if phase == "on" else "disabled"}
            if self.profile.sampling.top_p is not None:
                payload["top_p"] = self.profile.sampling.top_p
        if not st.get("tools_logged"):
            self._log("tools", tools=self.tools)
            st["tools_logged"] = True
        request_sha = payload_sha256(payload)
        params = {k: v for k, v in payload.items() if k not in ("messages", "tools")}
        if probe is None:
            self._log("request", sha256=request_sha, params=params)
        else:
            self._log("request", sha256=request_sha, params=params, probe=probe)
        current = fingerprint(tools, messages)  # what was sent, probe included
        _, shared_chars = shared_prefix(st.get("prefix"), current)
        prefix_break = classify(st.get("prefix"), current, trimmed=bool(st.get("trimmed")),
                                reset=bool(st.get("reset")))
        cache: dict[str, Any] = {"prefix_reuse_tokens": shared_chars // 4, "prefix_break": prefix_break}
        if st.pop("compacted", None):
            cache["compaction"] = "micro"  # this call followed a micro compaction (which itself took no step)
        with otel.chat_span(c.model, c.base_url, payload, context, cache) as span:
            t0 = time.perf_counter()
            try:
                resp = self._post(payload)
                resp.raise_for_status()
                data = resp.json()
                msg = data["choices"][0]["message"]
            except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as e:
                latency = (time.perf_counter() - t0) * 1000
                st["wall_s"] += latency / 1000
                st["errors"] += 1
                otel.chat_failed(span, e)
                if st["errors"] >= c.max_consecutive_errors:
                    return Action(None, abort=f"llm_errors ({type(e).__name__}: {str(e)[:120]})")
                return Action(None, meta={"llm_call": False, "latency_ms": latency, "context_tokens": context,
                                          "request_sha256": request_sha,
                                          "note": f"llm error: {type(e).__name__}: {str(e)[:200]}"})
            latency = (time.perf_counter() - t0) * 1000
            usage = data.get("usage") or {}
            pt, ct = int(usage.get("prompt_tokens") or 0), int(usage.get("completion_tokens") or 0)
            cached = reported_cached_tokens(usage)
            cache["cached_tokens"] = cached
            # Thinking "enabled" lets the model decide how long to think; DeepSeek reports what it spent here
            # (part of completion_tokens), and it can be 0 on a call even when thinking is on.
            reasoning = (usage.get("completion_tokens_details") or {}).get("reasoning_tokens")
            if reasoning is not None:
                cache["reasoning_tokens"] = int(reasoning)
            otel.chat_done(span, data, pt, ct, cached)
        st["tokens"] += pt + ct
        st["calls"] += 1
        st["wall_s"] += latency / 1000
        st["errors"] = 0
        if self.mech:
            self._count(pt, ct, cached, latency, side=False)
            if routed is not None:  # the record shows which steps the stronger model answered, for repricing
                self._acc["notes"].append(f"route_pro:{model}:{routed}")
                # the runner prices these tokens at the stronger model and the rest of the step at the run's model
                self._acc["routed"] = {"answer_model": model, "answer_prompt_tokens": pt,
                                       "answer_completion_tokens": ct, "answer_cached_tokens": int(cached or 0)}
        st["trimmed"] = st["reset"] = False
        meta = {"llm_call": True, "prompt_tokens": pt, "completion_tokens": ct, "latency_ms": latency,
                "context_tokens": context, "request_sha256": request_sha, **cache}

        content = re.sub(r"<think>.*?</think>", "", msg.get("content") or "", flags=re.S).strip()
        calls = []
        for i, tc in enumerate(msg.get("tool_calls") or []):
            fn = tc.get("function") or {}
            call_id = tc.get("id") or f"call_{st['calls']}_{i}"
            args, err = parse_arguments(fn.get("arguments"))
            name = str(fn.get("name") or "")
            calls.append({"id": call_id, "tool": self.alias_back.get(name, name), "args": args, "error": err,
                          "raw": fn.get("arguments") if isinstance(fn.get("arguments"), str) else json.dumps(args)})
        assistant: dict[str, Any] = {"role": "assistant", "content": content}
        if msg.get("reasoning_content"):
            # DeepSeek in thinking mode with tools requires every earlier turn's reasoning_content to be sent back
            # (a missing one is a 400); servers that do not use it ignore the field.
            assistant["reasoning_content"] = msg["reasoning_content"]
            meta["reasoning_chars"] = len(msg["reasoning_content"])
        if calls:
            assistant["tool_calls"] = [{"id": x["id"], "type": "function",
                                        "function": {"name": x["tool"], "arguments": x["raw"] or "{}"}} for x in calls]
        self._append(assistant)
        st["prefix"] = fingerprint(self.tools, st["messages"])  # the server now holds this prompt + reply
        if not calls:
            st["actions"] += 1
            st["nudge"] = True
            return Action(None, meta={**meta, "note": content[:200]})
        if self.cfg.action_mode == "code" and calls[0]["tool"] == codeact.CODE_TOOL and not calls[0]["error"]:
            if len(calls) > 1:  # one program per reply; the others are answered without running
                st["skipped"] = [{"id": x["id"], "name": x["tool"]} for x in calls[1:]]
                meta["calls_skipped"] = len(calls) - 1
            return self._start_program(calls[0], meta)
        limit = c.calls_per_reply
        if limit and len(calls) > limit:
            st["skipped"] = [{"id": x["id"], "name": x["tool"]} for x in calls[limit:]]
            meta["calls_skipped"] = len(calls) - limit
            calls = calls[:limit]
        st["queue"] = [{k: x[k] for k in ("id", "tool", "args", "error")} for x in calls[1:]]
        return self._emit(calls[0], meta)


def parse_arguments(raw: Any) -> tuple[Any, str | None]:
    """Return (args, error). Malformed arguments become an error the model will see."""
    if raw is None or raw == "":
        return {}, None
    if isinstance(raw, dict):
        return raw, None
    if not isinstance(raw, str):
        return raw, "malformed tool call: arguments must be a JSON object"
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as e:
        return raw, f"malformed tool call: arguments are not valid JSON ({e.msg} at char {e.pos})"
    if not isinstance(parsed, dict):
        return raw, "malformed tool call: arguments must be a JSON object"
    return parsed, None


def summarize(messages: list[dict[str, Any]], limit: int = 1500) -> str:
    """Deterministic digest of dropped messages: the calls made and what they returned."""
    lines = []
    for m in messages:
        if m["role"] == "assistant":
            for tc in m.get("tool_calls", []):
                lines.append(f"call {tc['function']['name']}({tc['function']['arguments'][:80]})")
            if m.get("content"):
                lines.append(f"said: {m['content'][:120]}")
        elif m["role"] == "tool":
            lines.append(f"  -> {m['content'][:160]}")
    text = "\n".join(lines)
    return text[-limit:]
