# ruff: noqa: E501  (the τ-bench user rules are kept verbatim, one rule per line)
"""Simulated tenants.

`LLMUser` is τ-bench's LLM user (tau_bench/envs/user.py, `LLMUserSimulationEnv.build_system_prompt`): the rules are
kept verbatim; two lines are added for this domain (answer in Chinese; the agent's notifications are part of what the
user sees). Like τ-bench, the conversation opens with the agent's greeting and the user model writes the first
message. `ScriptedUser` replays a task's fixed turns for CI.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx

STOP = "###STOP###"
GREETING = "您好，这里是安居公寓报修助手，请问有什么可以帮您？"

TAU_RULES = """Rules:
- Just generate one line at a time to simulate the user's message.
- Do not give away all the instruction at once. Only provide the information that is necessary for the current step.
- Do not hallucinate information that is not provided in the instruction. For example, if the agent asks for the order id but it is not mentioned in the instruction, do not make up an order id, just say you do not remember or have it.
- If the instruction goal is satisified, generate '###STOP###' as a standalone message without anything else to end the conversation.
- Do not repeat the exact instruction in the conversation. Instead, use your own words to convey the same information.
- Try to make the conversation as natural as possible, and stick to the personalities in the instruction."""

DOMAIN_LINES = """- Write in Chinese, the way a tenant types in a property app's chat.
- The agent's messages may include system notifications ([通知] ...) that arrived in your app; treat them as part of the agent's answer."""


def system_prompt(instruction: str) -> str:
    return f"You are a user interacting with an agent.\n\nInstruction: {instruction}\n{TAU_RULES}\n{DOMAIN_LINES}"


class LLMUser:
    def __init__(self, instruction: str, base_url: str = "https://api.deepseek.com", model: str = "deepseek-flash",
                 key_file: str = "~/.horizon-bench/deepseek.key", temperature: float = 1.0) -> None:
        key = Path(key_file).expanduser().read_text().strip()
        self.http = httpx.Client(base_url=base_url, timeout=120, headers={"Authorization": f"Bearer {key}"})
        self.model, self.temperature = model, temperature
        self.messages: list[dict[str, Any]] = [{"role": "system", "content": system_prompt(instruction)},
                                               {"role": "user", "content": GREETING}]
        self.usage = {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0, "prompt_cache_hit_tokens": 0}

    def _next(self) -> str:
        payload = {"model": self.model, "messages": self.messages, "temperature": self.temperature}
        if "deepseek" in str(self.http.base_url):
            payload["thinking"] = {"type": "disabled"}
        for _ in range(5):
            r = self.http.post("/chat/completions", json=payload)
            if r.status_code not in (429, 503):
                break
        r.raise_for_status()
        body = r.json()
        u = body.get("usage", {})
        self.usage["calls"] += 1
        for k in ("prompt_tokens", "completion_tokens", "prompt_cache_hit_tokens"):
            self.usage[k] += int(u.get(k, 0) or 0)
        text = (body["choices"][0]["message"].get("content") or "").strip()
        self.messages.append({"role": "assistant", "content": text})
        return text

    def first(self) -> str:
        return self._next()

    def reply(self, agent_text: str) -> str:
        self.messages.append({"role": "user", "content": agent_text})
        return self._next()


class ScriptedUser:
    """Sends the task's fixed turns in order, then stops; ignores what the agent says."""

    def __init__(self, turns: tuple[str, ...]) -> None:
        self.turns = list(turns)
        self.i = 0
        self.usage = {"calls": 0}

    def first(self) -> str:
        return self.reply("")

    def reply(self, agent_text: str) -> str:
        if self.i >= len(self.turns):
            return STOP
        self.i += 1
        return self.turns[self.i - 1]


def is_stop(text: str) -> bool:
    return STOP in text
