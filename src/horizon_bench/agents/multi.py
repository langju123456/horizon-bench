"""Two agents, split by pace (T5, variants ``split`` and ``split_k8``): a controller that holds the temperature
every step and a supervisor for alarms, notes and the report.

* **Schedule**: one tool call per plant step, as always. The supervisor acts every K-th step (K = 4, or 8 with
  ``split_k8``) and in the last three steps of every session and of the run; the controller acts on all other
  steps. ``schedule`` is a pure function of the step, so there is nothing to restore after a crash.
* **Roles and permissions**: each role is an LLMAgent with its own message list, system prompt and tool list. A
  call outside the role's tools is turned into an invalid action (it counts as one).
* **Messages**: ``send_message(to, text)`` appends to the inbox in the toolbox (harness state, in the checkpoint).
  A role gets its unread messages the next time it acts, through the warning channel, and the role's delivery
  cursor (``delivered``) moves in the same policy state. Both live in the step's checkpoint, which commits with
  the step in one transaction, so a message is delivered exactly once: a crash before the commit rolls back the
  delivery and the cursor together, and the resumed step delivers it again, once.
* **Results**: a tool result belongs to the role that made the call. The step after a role acts, the result is
  kept (``stash``) until that role acts again.
"""

from __future__ import annotations

import copy
from dataclasses import replace
from typing import Any

import httpx

from horizon_bench.agents.base import Action, Observation, Policy
from horizon_bench.agents.llm import LLMAgent
from horizon_bench.family import Family
from horizon_bench.spec import RunSpec

ROLE_TOOLS = {
    "controller": ("read_sensor", "set_coolant", "set_feed", "send_message"),
    "supervisor": ("read_sensor", "get_alarms", "ack_alarm", "write_note", "read_notes", "finish", "send_message"),
}
ROLE_PROMPT = {
    "controller": "\n\nYOUR ROLE: CONTROLLER. Two agents run this shift. You hold the temperature: read the "
                  "temperature and move coolant and feed. You act on most steps. Another agent, the supervisor, "
                  "handles alarms, notes and the final report; tell it about anything it must know with "
                  "send_message(to='supervisor').",
    "supervisor": "\n\nYOUR ROLE: SUPERVISOR. Two agents run this shift. You handle alarms (get_alarms, ack_alarm), "
                  "notes for the next session and the final report (finish). You act every {k} steps and in the "
                  "last three steps of every session and of the shift. Another agent, the controller, holds the "
                  "temperature; ask it for anything with send_message(to='controller').",
}


def schedule(step: int, k: int, session_len: int, horizon: int) -> str:
    """Who acts at this step."""
    if step % session_len >= session_len - 3 or step >= horizon - 3 or step % k == k - 1:
        return "supervisor"
    return "controller"


class MultiAgentPolicy(Policy):
    name = "llm-split"

    def __init__(self, spec: RunSpec, family: Family, transport: httpx.BaseTransport | None = None,
                 api_key: str | None = None) -> None:
        if family.name != "reactor":
            raise ValueError("the controller / supervisor split is defined for the reactor family")
        self.spec, self.k = spec, 8 if "split_k8" in spec.variants else 4
        self.roles: dict[str, LLMAgent] = {}
        for role, allowed in ROLE_TOOLS.items():
            agent = LLMAgent(spec, family, transport=transport, api_key=api_key)
            agent.system += ROLE_PROMPT[role].format(k=self.k)
            agent.tools = [t for t in agent.tools if t["function"]["name"] in allowed]
            self.roles[role] = agent
        self.st: dict[str, Any] = self._fresh()

    @staticmethod
    def _fresh() -> dict[str, Any]:
        return {"last_role": None, "stash": {"controller": None, "supervisor": None},
                "delivered": {"controller": 0, "supervisor": 0}}

    # ---- state -----------------------------------------------------------------------------------
    def get_state(self) -> dict[str, Any]:
        return {**copy.deepcopy(self.st), "roles": {r: a.get_state() for r, a in self.roles.items()}}

    def set_state(self, state: dict[str, Any]) -> None:
        state = copy.deepcopy(state)
        for role, agent in self.roles.items():
            agent.set_state(state["roles"][role])
        self.st = {k: v for k, v in state.items() if k != "roles"}

    def drain_events(self) -> list[dict[str, Any]]:
        return [{**e, "role": role} for role, agent in self.roles.items() for e in agent.drain_events()]

    def start_session(self, session: int, step: int) -> None:
        for agent in self.roles.values():
            agent.start_session(session, step)
        self.st["stash"] = {"controller": None, "supervisor": None}  # the conversations that owned them are gone
        self.st["last_role"] = None

    # ---- one step --------------------------------------------------------------------------------
    def act(self, obs: Observation) -> Action:
        st = self.st
        if st["last_role"] is not None:  # this observation answers the previous step's caller
            st["stash"][st["last_role"]] = {"result": obs.result, "warnings": list(obs.warnings)}
        role = schedule(obs.step, self.k, self.spec.session_len, self.spec.horizon)
        mine = st["stash"][role] or {"result": None, "warnings": []}
        st["stash"][role] = None
        warnings = list(mine["warnings"])
        unread = [m for m in obs.harness.get("inbox", []) if m["to"] == role and m["id"] > st["delivered"][role]]
        if unread:
            other = "supervisor" if role == "controller" else "controller"
            warnings.append(f"MESSAGES from the {other}: " + " | ".join(
                f"#{m['id']} (step {m['step']}): {m['text']}" for m in unread))
            st["delivered"][role] = max(m["id"] for m in unread)
        action = self.roles[role].act(Observation(obs.step, obs.session, mine["result"], warnings, obs.harness))
        st["last_role"] = role
        action = replace(action, meta={**action.meta, "role": role})
        if action.tool is not None and action.error is None:
            if action.tool not in ROLE_TOOLS[role]:
                return replace(action, error=f"the {role} may not call {action.tool}")
            if action.tool == "send_message" and isinstance(action.args, dict) and action.args.get("to") == role:
                return replace(action, error="send_message must go to the other agent")
        return action
