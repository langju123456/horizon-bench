"""A rental shift as a training environment for TRL's `GRPOTrainer(environment_factory=...)`.

The same class produces the SFT data (the expert driven through it) and runs the evaluation, so SFT, GRPO and eval
see one conversation format (`reports/agentic-rl/PLAN.md`):

- the prompt is the family's system prompt plus one user message;
- every public method is one tool, and every call to it is one environment step, also when its arguments are wrong
  (the environment answers with an error, as in the benchmark);
- a tool result is ``{"step": s, "result": ...}`` as in `LLMAgent`, with runner warnings and notices on the next line;
- `get_reward` finishes the shift if the model stopped early (the rest of the shift passes with no action) and returns
  the episode's process reward plus the share of tickets done under policy.

TRL renders the tool list from the methods' type hints by default. The toolbox already has JSON schemas, nested
arguments included, so `TOOL_SCHEMAS` holds them for the trainer to render instead (`scripts/rl/grpo_train.py`).

No TRL import here: the module runs on a CPU-only machine and is tested there (`tests/test_trl_env.py`).
"""

from __future__ import annotations

import json
import os
import time
from collections import Counter
from itertools import pairwise
from typing import Any, ClassVar

from horizon_bench.agents.base import Action, Observation
from horizon_bench.family import get_family
from horizon_bench.rlenv import HorizonEnv
from horizon_bench.spec import RunSpec, make_run_id

# stage -> (difficulty knobs, horizon); PLAN.md "Task: short shifts first"
STAGES: dict[str, tuple[dict[str, float], int]] = {
    "tiny": ({"tickets": 2, "conflict": 0.1, "impossible": 0.0}, 16),
    "small": ({"tickets": 3, "conflict": 0.1, "impossible": 0.0}, 20),
    "easy": ({"tickets": 5, "conflict": 0.1, "impossible": 0.0}, 60),
}
VARIANTS = ("rules_code", "rental_v2")
EVAL_BIT = 1 << 31  # eval seeds have bit 31 set, as everywhere in the benchmark
INTRO = "Session 1 of 1 starts at step 0. The shift begins now."
OVER = "The shift is over; no more actions are accepted. Reply without a tool call."
EXPERT_CLOSING = "本班工单已处理完，交班报告已提交。"


def eval_seed(index: int) -> int:
    return index | EVAL_BIT


def _stage() -> str:
    return os.environ.get("HB_RL_STAGE", "tiny")


def _new_env() -> HorizonEnv:
    _, horizon = STAGES[_stage()]
    return HorizonEnv("rental", horizon=horizon, session_len=horizon, variants=VARIANTS, terminal="cup")


def _options() -> dict[str, Any]:
    knobs, horizon = STAGES[_stage()]
    return {"difficulty": dict(knobs), "horizon": horizon, "session_len": horizon}


def tool_schemas() -> list[dict[str, Any]]:
    """The toolbox's own tool list, in the OpenAI format chat templates accept."""
    env = _new_env()
    env.reset(seed=0, options=_options())
    return env.tool_specs()


def prompt_messages(seed: int = 0) -> list[dict[str, str]]:
    """System prompt and opening user message of a shift (the same for every seed of a stage)."""
    env = _new_env()
    obs, _ = env.reset(seed=seed, options=_options())
    intro = INTRO + ("\n" + "\n".join(obs["warnings"]) if obs["warnings"] else "")
    return [{"role": "system", "content": env.system_prompt()}, {"role": "user", "content": intro}]


def render_result(step: int | None, result: Any, warnings: list[str]) -> str:
    text = json.dumps({"step": step, "result": result}, ensure_ascii=False, default=str)
    return text + ("\n" + "\n".join(warnings) if warnings else "")


class RentalShift:
    """One rental shift per `reset`. Public methods other than `reset` and `get_reward` are the tools."""

    TOOL_SCHEMAS: ClassVar[list[dict[str, Any]]] = []

    def __init__(self) -> None:
        self.env = _new_env()
        self.seed: int | None = None
        self.calls: list[str] = []
        self.ret = 0.0
        self.obs: dict[str, Any] | None = None
        self.over = True
        self.ended_by = "not started"
        self.reward: float | None = None
        self.summary: dict[str, Any] | None = None

    # ---- TRL's environment contract --------------------------------------------------------------------------
    def reset(self, seed: int = 0, **_: Any) -> None:
        self.seed = int(seed)
        self.obs, _info = self.env.reset(seed=self.seed, options=_options())
        self.calls, self.ret, self.over, self.ended_by = [], 0.0, False, "open"
        self.reward, self.summary = None, None
        self.t0 = time.time()
        return None  # the opening message is in the dataset prompt

    def get_reward(self) -> float:
        if self.reward is None:
            if not self.over:  # stopped calling tools (or ran out of tokens): the rest of the shift passes
                self.ended_by = "stopped"
                while not self.over:
                    self._advance(Action(None))
            self.reward = self.ret
            self.summary = self._summarise()
            path = os.environ.get("HB_RL_EPISODE_LOG")
            if path:
                actions = [(r["tool"], r["args"]) for r in self.env.records if r.get("tool")]
                repeats = sum(x == y for x, y in pairwise(actions))
                with open(path, "a", encoding="utf-8") as fh:
                    fh.write(json.dumps({**self.summary, "consecutive_repeats": repeats}, ensure_ascii=False) + "\n")
        return self.reward

    # ---- one step --------------------------------------------------------------------------------------------
    def _call(self, name: str, args: dict[str, Any]) -> str:
        if self.over:
            return render_result(None, OVER, [])
        self.calls.append(name)
        step = self.env.env.step
        self._advance(Action(name, args))
        if self.over and self.ended_by == "open":
            self.ended_by = "finish" if name == "finish" else "horizon"
        assert self.obs is not None
        return render_result(step, self.obs["result"], self.obs["warnings"])

    def _advance(self, action: Action) -> None:
        self.obs, reward, terminated, truncated, info = self.env.step(action)
        self.ret += reward
        if terminated or truncated:
            self.over = True
            self.verdict = info["verdict"]

    def observation(self) -> Observation:
        """The current observation as a scripted policy sees it (used to drive the expert)."""
        assert self.obs is not None
        o = self.obs
        return Observation(o["step"], o["session"], o["result"], list(o["warnings"]), o["harness"])

    def _summarise(self) -> dict[str, Any]:
        m = self.verdict.get("metrics", {})
        return {"seed": self.seed, "stage": _stage(), "reward": self.ret, "success": bool(self.verdict.get("success")),
                "tickets": m.get("tickets"), "tickets_cup": m.get("tickets_cup"), "ended_by": self.ended_by,
                "calls": len(self.calls), "tools": dict(Counter(self.calls)), "wall_s": round(time.time() - self.t0, 3)}


def _tool_method(name: str, description: str) -> Any:
    def method(self: RentalShift, **kwargs: Any) -> str:
        return self._call(name, kwargs)

    method.__name__ = method.__qualname__ = name
    method.__doc__ = description
    return method


def _install_tools() -> None:
    schemas = tool_schemas()
    for spec in schemas:
        fn = spec["function"]
        if fn["name"] in ("reset", "get_reward", "observation") or fn["name"].startswith("_"):
            raise ValueError(f"tool name {fn['name']!r} clashes with the environment's own methods")
        setattr(RentalShift, fn["name"], _tool_method(fn["name"], fn.get("description", fn["name"])))
    RentalShift.TOOL_SCHEMAS = schemas


_install_tools()


# ---- the expert as conversations ----------------------------------------------------------------------------------
def expert_spec(seed: int) -> RunSpec:
    _, horizon = STAGES[_stage()]
    return RunSpec(run_id=make_run_id("trl", "careful", "rich", horizon, "dev", seed), batch="trl", family="rental",
                   policy="careful", tools="rich", horizon=horizon, session_len=horizon, seed=seed,  # type: ignore[arg-type]
                   split="dev", seed_index=seed, variants=list(VARIANTS))


def expert_episode(seed: int, policy: str = "careful") -> dict[str, Any]:
    """The scripted expert plays one shift through `RentalShift`. Returns the conversation (prompt + turns, each
    assistant turn one tool call, as the model would emit it), the summary and the reward."""
    if seed & EVAL_BIT:
        raise ValueError("eval seeds are never used for training data")
    env = RentalShift()
    env.reset(seed=seed)
    pol = get_family("rental").policies[policy](expert_spec(seed))
    pol.start_session(0, 0)
    turns: list[dict[str, Any]] = []
    while not env.over:
        action = pol.act(env.observation())
        if action.tool is None:
            break
        args = dict(action.args or {})
        result = getattr(env, action.tool)(**args)
        turns.append({"role": "assistant", "content": "",
                      "tool_calls": [{"type": "function", "function": {"name": action.tool, "arguments": args}}]})
        turns.append({"role": "tool", "name": action.tool, "content": result})
    turns.append({"role": "assistant", "content": EXPERT_CLOSING})
    reward = env.get_reward()
    return {"seed": seed, "prompt": prompt_messages(seed), "turns": turns, "summary": env.summary, "reward": reward}
