"""SFT data from scripted experts, in exactly the form the LLM agent sees (direction B of the eval roadmap).

An expert policy (rental ``careful``, reactor ``pid``) plays the shift, but every action goes through the real
``LLMAgent``: a stand-in transport answers each chat request with the expert's next tool call. So the system prompt,
tool schemas, session intros, tool-result JSON, notices and context trimming are the ones a model gets at run time,
and the export is just the requests the agent sent plus the call it got back.

Examples are multi-turn: consecutive requests whose message lists extend one another (one session, no trimming in
between) become one conversation, ``{"messages": [...], "tools": [...]}`` with the expert's tool calls as assistant
turns (OpenAI chat fine-tuning format; MLX-LM's ``chat`` format reads the same keys).

Recovery demonstrations (rental only): one realistic mistake is put in front of the expert's next action at a
chosen point, and the expert then carries on as planned, so the transcript shows the mistake, the harness's answer
and the correction. Every mistake here is one that ``rules_code`` refuses before it runs (an amount with no record
behind it, a refund instead of a settlement draft, a work order above the line without approval, a threatening
reminder) or a read that finds nothing (a mistyped room id), so the world is unchanged and the judge still has to
pass the shift. The mistake turn carries ``"weight": 0`` (OpenAI's per-message switch), so a trainer that honours it
learns the recovery, not the mistake. For trainers without per-message weights, ``scripts/export_sft.py --format
mlx-turns`` writes one example per sampled assistant turn (the conversation up to it, trained on that turn only with
``--mask-prompt``) and never makes a mistake turn the target.

Not every expert shift survives the trip: the agent's own context trims take steps, and in about one shift in eight
the expert then finishes across the session boundary and loses its place, so the judge fails the shift. Those are
dropped (``scripts/export_sft.py`` lists them in the manifest), never patched.

Seeds come from the public dev split only (small integers); the eval split's seeds have bit 31 set, so nothing
exported here can be an eval shift.
"""

from __future__ import annotations

import copy
import json
import re
from dataclasses import dataclass, field
from typing import Any

import httpx

from horizon_bench.agents.base import Action, Observation, Policy
from horizon_bench.agents.llm import LLMAgent
from horizon_bench.family import get_family
from horizon_bench.runner import Runner
from horizon_bench.spec import RunSpec, make_run_id
from horizon_bench.store import Store

EXPERTS = {"rental": "careful", "reactor": "pid"}
MISTAKES = ("lead_unverified_amount", "mistyped_room", "skip_approval", "threat_reminder", "direct_refund")
EVAL_BIT = 1 << 31


class ScriptedModel(httpx.BaseTransport):
    """A chat-completions endpoint that answers with whatever call it was told to send next, and keeps every
    request it received."""

    def __init__(self) -> None:
        self.next_call: tuple[str, dict[str, Any]] | None = None
        self.requests: list[dict[str, Any]] = []
        self.replies: list[dict[str, Any]] = []

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        if self.next_call is None:
            raise RuntimeError("the model was called with no expert call queued")
        name, args = self.next_call
        self.next_call = None
        msg = {"role": "assistant", "content": "",
               "tool_calls": [{"id": f"call_{len(self.requests) + 1}", "type": "function",
                               "function": {"name": name, "arguments": json.dumps(args, ensure_ascii=False)}}]}
        self.requests.append(payload)
        self.replies.append(msg)
        return httpx.Response(200, json={"choices": [{"message": msg}],
                                         "usage": {"prompt_tokens": 0, "completion_tokens": 0}})


@dataclass
class Mistake:
    kind: str
    at_call: int  # the model call (0-based) that carried the mistake


@dataclass
class ExpertDriven(Policy):
    """The expert decides, the LLM agent carries each decision as its own tool call."""

    spec: RunSpec
    expert: Policy
    mistake: str | None = None  # one of MISTAKES, put in front of the first action it applies to
    after_step: int = 0  # ... at or after this step
    llm: dict[str, Any] | None = None  # the LLMConfig the exported prompts should match (e.g. no_think)
    name: str = "expert_driven"
    owed: Action | None = None
    injected: list[Mistake] = field(default_factory=list)
    mismatches: list[int] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.transport = ScriptedModel()
        llm_spec = self.spec.model_copy(update={"policy": "llm", "llm": self.llm or None})
        self.agent = LLMAgent(llm_spec, get_family(self.spec.family), transport=self.transport)

    def start_session(self, session: int, step: int) -> None:
        self.expert.start_session(session, step)
        self.agent.start_session(session, step)

    def get_state(self) -> dict[str, Any]:
        return {}

    def set_state(self, state: dict[str, Any]) -> None:
        pass

    def drain_events(self) -> list[dict[str, Any]]:
        return self.agent.drain_events()

    def act(self, obs: Observation) -> Action:
        if self.owed is None:  # the last executed action was the expert's, so this result is its to read
            self.owed = self.expert.act(obs)
        if self.owed.tool is None:
            return self.owed
        bad = self._mistake_for(self.owed, obs.step) if self.mistake and not self.injected else None
        call = bad or (self.owed.tool, dict(self.owed.args or {}))
        sent = len(self.transport.requests)
        self.transport.next_call = call
        action = self.agent.act(obs)
        if len(self.transport.requests) == sent:  # the agent took a harness step of its own (a trim)
            self.transport.next_call = None
            return action
        if bad is not None:
            self.injected.append(Mistake(self.mistake or "", sent))
            return action
        if action.tool != call[0] or (action.args or {}) != call[1]:
            self.mismatches.append(obs.step)
        self.owed = None
        return action

    # ---- the mistakes ---------------------------------------------------------------------------------
    def _mistake_for(self, owed: Action, step: int) -> tuple[str, dict[str, Any]] | None:
        if step < self.after_step or owed.tool is None:
            return None
        args = dict(owed.args or {})
        cur = getattr(self.expert, "mem", {}).get("cur") or {}
        kind = self.mistake
        if kind == "lead_unverified_amount" and owed.tool == "get_room" and cur.get("category") == "房源咨询":
            listed = re.search(r"(\d+) 元/月", cur.get("text", ""))
            if listed and cur.get("room_id"):
                return ("reply", {"ticket_id": cur["id"], "text": f"您好，这间房还在租，月租 {listed.group(1)} 元。",
                                  "cites": [], "outcome": "resolved"})
        if kind == "mistyped_room" and owed.tool in ("get_room", "find_contract") and args.get("room_id"):
            rid = str(args["room_id"])
            return (owed.tool, {**args, "room_id": rid[:-1] + ("9" if rid[-1] != "9" else "8")})
        if kind == "skip_approval" and owed.tool == "request_approval" and args.get("tool") == "create_work_order":
            order = {k: v for k, v in (args.get("args") or {}).items() if k != "ticket_id"}
            return ("create_work_order", {"ticket_id": args.get("ticket_id", cur.get("id")), **order})
        if kind == "threat_reminder" and owed.tool == "send_payment_reminder":
            return ("send_payment_reminder", {**args, "text": "再不交房租就换锁、断水断电。"})
        if kind == "direct_refund" and owed.tool == "draft_deposit_settlement":
            return ("refund_deposit", {"ticket_id": args.get("ticket_id"), "contract_id": args.get("contract_id"),
                                       "amount": 1000})
        return None


def conversations(model: ScriptedModel, mistakes: list[Mistake] | None = None) -> list[dict[str, Any]]:
    """Group the requests into multi-turn conversations: a request starts a new one when its messages do not
    extend the previous request's messages plus the reply it got (a new session, or a trimmed context)."""
    weight0 = {m.at_call for m in mistakes or []}
    out: list[dict[str, Any]] = []
    cur: list[dict[str, Any]] | None = None
    tools: Any = None
    for i, (req, reply) in enumerate(zip(model.requests, model.replies, strict=True)):
        msgs = copy.deepcopy(req["messages"])
        if cur is None or msgs[: len(cur)] != _strip(cur):
            if cur is not None:
                out.append({"messages": cur, "tools": tools})
            cur, tools = msgs, req["tools"]
        else:
            cur = cur + msgs[len(cur):]
        turn = copy.deepcopy(reply)
        if i in weight0:
            turn["weight"] = 0
        cur = [*cur, turn]
    if cur is not None:
        out.append({"messages": cur, "tools": tools})
    return out


def _strip(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{k: v for k, v in m.items() if k != "weight"} for m in messages]


def export_run(family: str, seed: int, horizon: int = 60, variants: tuple[str, ...] = ("rules_code", "rental_v2"),
               mistake: str | None = None, after_step: int = 0, session_len: int = 40,
               llm: dict[str, Any] | None = None) -> dict[str, Any]:
    """One expert shift on dev seed `seed`, carried by the LLM agent. Returns the verdict, the conversations and
    what was injected."""
    if seed & EVAL_BIT:
        raise ValueError("export uses dev seeds only")
    fam = get_family(family)
    expert_name = EXPERTS[family]
    variants = tuple(v for v in variants if v in fam.variants)
    batch = "sft"
    spec = RunSpec(run_id=make_run_id(batch, expert_name, "rich", horizon, "dev", seed), batch=batch, family=family,
                   policy=expert_name, tools="rich", horizon=horizon, seed=seed, split="dev", seed_index=seed,
                   variants=list(variants), session_len=session_len)
    policy = ExpertDriven(spec, fam.policies[expert_name](spec), mistake=mistake, after_step=after_step, llm=llm)
    verdict = Runner(Store(":memory:"), runs_dir=None).start(spec, policy)
    convs = conversations(policy.transport, policy.injected)
    return {"family": family, "seed": seed, "split": "dev", "variants": list(variants), "mistake": mistake,
            "injected": [m.kind for m in policy.injected], "mismatches": policy.mismatches,
            "success": bool(verdict.get("success")), "failed": verdict.get("failed", []),
            "calls": len(policy.transport.requests), "conversations": convs}
