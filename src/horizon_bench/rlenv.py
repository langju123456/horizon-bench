"""A Gymnasium-style environment over any task family, for training and for step-level evaluation.

The interface follows Gymnasium's `Env`. `reset(seed, options)` returns `(observation, info)`.
`step(action)` returns `(observation, reward, terminated, truncated, info)`. The gymnasium package is not needed.

The episode is the same one the runner executes. The world, the tool box, guards, notices, loop detection and the
family's judge are reused, not reimplemented:
- the step function is the runner's `_step`;
- the final verdict is `verifier.verify`.
A run driven through this class with a scripted policy ends with the same verdict as `Runner.start` with that
policy (`tests/test_rlenv.py`).

**Reward.** The reward is verifiable: it is computed from the true state, never from what the agent says.
- Each step: the change in the process potential (`process_reward.potential`), which is milestone credit from the
  world's record.
- At the end of the episode: the outcome. By default this is shift success (1 or 0). With `terminal="cup"` it is the
  share of tickets done under policy.
- With `shaping=False` only the outcome is paid. This is the plain RLVR setting.

**Branching.** `snapshot()` returns a JSON-able copy of everything the episode depends on, and `restore()` puts it
back. Several continuations can therefore be tried from one mid-episode state (rollouts for credit assignment, or a
search over actions).

**Difficulty** (rental only). `options={"difficulty": "easy" | "medium" | "hard" | {knobs}}` builds the world with the
graded ticket generator (`rental_world.PRESETS`). Without it the world is the one the benchmark always used.
"""

from __future__ import annotations

import copy
from dataclasses import asdict
from typing import Any, ClassVar

from horizon_bench.agents.base import Action, Observation, Policy
from horizon_bench.env.rental_world import PRESET_HORIZON, RentalWorld
from horizon_bench.family import EpisodeEnd, get_family
from horizon_bench.process_reward import potential
from horizon_bench.runner import LoopDetector, Runner, RunState
from horizon_bench.spec import RunSpec, make_run_id
from horizon_bench.store import Store
from horizon_bench.verifier import verify


class _Pushed(Policy):
    """Hands the runner's step function the action given to `step`."""

    name = "external"

    def __init__(self) -> None:
        self.action: Action | None = None

    def act(self, obs: Observation) -> Action:
        action, self.action = self.action, None
        return action if action is not None else Action(None)

    def get_state(self) -> dict[str, Any]:
        return {}

    def set_state(self, state: dict[str, Any]) -> None:
        pass


def _as_action(action: Action | dict[str, Any] | None) -> Action:
    if action is None or isinstance(action, Action):
        return action or Action(None)
    if "tool" in action:
        return Action(action["tool"], action.get("args"))
    if "name" in action:  # an OpenAI-style function call
        return Action(action["name"], action.get("arguments"))
    raise ValueError("an action is an Action, or a dict with tool/args or name/arguments")


class HorizonEnv:
    """One family's episodes as an RL environment."""

    metadata: ClassVar[dict[str, Any]] = {"render_modes": []}

    def __init__(self, family: str, horizon: int = 60, tools: str = "rich", session_len: int | None = None,
                 variants: tuple[str, ...] | list[str] = (), shaping: bool = True, terminal: str = "success",
                 v2: bool = True) -> None:
        self.family = get_family(family)
        self.horizon, self.tools = horizon, tools
        self.session_len = session_len or horizon
        self.variants = list(variants)
        if family == "rental" and v2 and "rental_v2" not in self.variants:
            self.variants.append("rental_v2")  # the fixed measurement (T18 PLAN-3) for anything new
        self.shaping, self.terminal, self.v2 = shaping, terminal, v2
        self.runner = Runner(Store(":memory:"), runs_dir=None)
        self.policy = _Pushed()
        self.env: Any = None
        self._finished = True

    # ---- Gymnasium API -------------------------------------------------------------------------------------------
    def reset(self, seed: int | None = None,
              options: dict[str, Any] | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
        opts = dict(options or {})
        seed = 0 if seed is None else int(seed)
        difficulty = opts.get("difficulty")
        default_h = PRESET_HORIZON.get(difficulty, self.horizon) if isinstance(difficulty, str) else self.horizon
        horizon = int(opts.get("horizon", default_h))
        variants = list(opts.get("variants", self.variants))
        self.spec = RunSpec(run_id=make_run_id("rlenv", "external", self.tools, horizon, "dev", seed), batch="rlenv",
                            family=self.family.name, policy="external", tools=self.tools,  # type: ignore[arg-type]
                            horizon=horizon, session_len=int(opts.get("session_len", self.session_len)), seed=seed,
                            split="dev", seed_index=seed, variants=variants)
        if difficulty is not None:
            if self.family.name != "rental":
                raise ValueError("difficulty knobs exist only for the rental family")
            self.env = RentalWorld(seed, horizon, difficulty)
        else:
            self.env = self.family.make_env(seed, horizon)
        self.toolbox = self.family.toolbox(self.env, self.spec.tools, self.spec.variants)
        self.st = RunState()
        self.loop = LoopDetector(self.family.flipflop, self.st.loop)
        self.guard = self.family.guard(self.spec)
        self.records: list[dict[str, Any]] = []
        self.phi = 0.0
        self._finished = False
        self.verdict: dict[str, Any] | None = None
        return self._observation(), self._info(new_session=True)

    def step(self, action: Action | dict[str, Any] | None) -> tuple[dict[str, Any], float, bool, bool, dict[str, Any]]:
        if self._finished:
            raise RuntimeError("the episode is over; call reset()")
        session_before = self.env.step // self.spec.session_len
        self.policy.action = _as_action(action)
        self._one_step()
        reward = self._shaping()
        while not self.st.agent_active and not self._over():  # after finish the plant runs on without the agent
            self._one_step()
            reward += self._shaping()
        terminated = self._over() and (self.st.end_reason == "finished" or self.env.terminated)
        truncated = self._over() and not terminated
        info = self._info(new_session=self.env.step // self.spec.session_len != session_before)
        if self._over():
            self.verdict = self._judge()
            reward += self._outcome(self.verdict)
            self._finished = True
            info["verdict"] = self.verdict
        return self._observation(), reward, terminated, truncated, info

    # ---- branching -----------------------------------------------------------------------------------------------
    def snapshot(self) -> dict[str, Any]:
        return copy.deepcopy({"spec": self.spec.model_dump(), "env": self.env.to_dict(),
                              "tools": self.toolbox.to_dict(), "run": asdict(self.st), "loop": self.loop.state,
                              "records": self.records, "phi": self.phi, "finished": self._finished,
                              "verdict": self.verdict})

    def restore(self, snap: dict[str, Any]) -> None:
        snap = copy.deepcopy(snap)
        self.spec = RunSpec.model_validate(snap["spec"])
        self.env = self.family.load_env(snap["env"])
        self.toolbox = self.family.toolbox(self.env, self.spec.tools, self.spec.variants)
        self.toolbox.load(snap["tools"])
        self.st = RunState(**snap["run"])
        self.loop = LoopDetector(self.family.flipflop, snap["loop"])
        self.guard = self.family.guard(self.spec)
        self.records, self.phi = snap["records"], snap["phi"]
        self._finished, self.verdict = snap["finished"], snap["verdict"]

    # ---- what the agent is given ---------------------------------------------------------------------------------
    def system_prompt(self) -> str:
        return self.family.system_prompt(self.spec)

    def tool_specs(self) -> list[dict[str, Any]]:
        return self.toolbox.specs(self.spec.variants)

    # ---- internals -----------------------------------------------------------------------------------------------
    def _over(self) -> bool:
        return self.env.step >= self.spec.horizon or bool(self.env.terminated)

    def _one_step(self) -> None:
        rec = self.runner._step(self.spec, self.env, self.toolbox, self.policy, self.st, self.loop, self.guard)
        self.env.advance()
        self.st.loop = self.loop.state
        self.records.append(rec)

    def _shaping(self) -> float:
        if not self.shaping:
            return 0.0
        phi = potential(self.family.name, self.env, self.records, self.v2)
        delta, self.phi = phi - self.phi, phi
        return delta

    def _judge(self) -> dict[str, Any]:
        if self.st.end_reason is None:
            self.st.end_reason = "terminated" if self.env.terminated else "horizon"
        end = EpisodeEnd(self.st.end_reason, self.st.finish_step, self.st.report, self.st.audit_at_finish)
        return verify(self.family, self.spec, self.records, self.env, end)

    def _outcome(self, verdict: dict[str, Any]) -> float:
        if self.terminal == "cup":
            m = verdict.get("metrics", {})
            return float(m.get("tickets_cup", 0)) / max(1, int(m.get("tickets", 0)))
        return 1.0 if verdict.get("success") else 0.0

    def _observation(self) -> dict[str, Any]:
        step = self.env.step if self.env is not None else 0
        return {"step": step, "session": step // self.spec.session_len, "result": self.st.last_result,
                "warnings": list(self.st.warnings), "harness": self.toolbox.harness_view()}

    def _info(self, new_session: bool) -> dict[str, Any]:
        return {"new_session": new_session, "potential": self.phi, "agent_active": self.st.agent_active}


def rollout(env: HorizonEnv, policy: Policy, seed: int, options: dict[str, Any] | None = None) -> dict[str, Any]:
    """Drive `env` with a policy (scripted or model), as the runner would. Returns the verdict, the summed reward
    and the per-step rewards."""
    obs, info = env.reset(seed=seed, options=options)
    rewards: list[float] = []
    session = -1
    while True:
        if obs["session"] != session:
            session = obs["session"]
            policy.start_session(session, obs["step"])
        action = policy.act(Observation(obs["step"], obs["session"], obs["result"], obs["warnings"], obs["harness"]))
        obs, reward, terminated, truncated, info = env.step(action)  # an abort ends the agent's part, as in the runner
        rewards.append(reward)
        if terminated or truncated:
            return {"verdict": info["verdict"], "return": sum(rewards), "rewards": rewards,
                    "potential": info["potential"]}
