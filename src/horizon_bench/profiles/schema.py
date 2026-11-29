"""Harness profiles: the only things allowed to differ per model. Anything else is the harness itself.

A key is ``provider`` (defaults for every model of that provider) or ``provider:model`` (one model). A run's profile
is resolved in that order on top of the harness default (an empty profile), with three merge rules:

1. scalars (``system_prompt_suffix``, fields of ``sampling`` / ``context`` / ``tool_call``): the later one wins when
   it sets a value; ``None`` leaves the earlier value;
2. dicts (``tool_description_overrides``, ``tool_aliases``, ``reasoning``): merged key by key, the later key wins;
3. lists (``excluded_tools``, ``extra_middleware``, ``excluded_middleware``): union; a middleware that any level
   excludes is not active even if another level adds it.

Files live in ``profiles/<key with ":" replaced by "__">.json``. The resolved profile and its sha256 go into the
run's LLM settings, and the batch name carries the first 8 hex digits.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

PROFILE_DIR = Path("profiles")
MIDDLEWARE = ("loop_detection", "pre_finish_check", "pre_finish_review", "schema_error_feedback",
              "step_budget_notice", "tool_result_reflection")
MIDDLEWARE_DOC = {  # what each one does, for people and for the hb tune proposer
    "loop_detection": "after a tool result: if the same call was made three times in the last six, a note asks the "
                      "model to decide from what it has or do something else",
    "pre_finish_check": "holds the first finish back (one step) and asks for fresh sensor and alarm readings and "
                        "evidence-only events before finishing again",
    "pre_finish_review": "holds the first finish back only if a second one still fits before the end; asks to check "
                         "each reported event against results already seen, no new readings, and says steps left",
    "schema_error_feedback": "after an argument error, sends the tool's JSON schema back so the model can resend "
                             "(tool_call.retry_on_schema_error times per tool)",
    "step_budget_notice": "one note when 20 % and one when 10 % of the steps are left, asking to fit the report in",
    "tool_result_reflection": "a system-prompt line: before each call, state what the last result shows",
}
PHASES = ("session_start", "normal", "handoff", "final_report")


class Sampling(BaseModel):
    model_config = ConfigDict(extra="forbid")
    temperature: float | None = None
    top_p: float | None = None


class ContextSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    trim_keep: int | None = None
    compaction_mode: Literal["window", "micro", "summary"] | None = None
    compaction_threshold: int | None = None  # the context budget, in estimated tokens


class ToolCallSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    parallel: bool | None = None  # False: one tool call per reply (calls_per_reply = 1)
    max_tools_per_step: int | None = None  # the same switch with a number
    retry_on_schema_error: int | None = None  # how many schema replies schema_error_feedback gives per tool


class HarnessProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    system_prompt_suffix: str | None = None
    tool_description_overrides: dict[str, str] = Field(default_factory=dict)
    excluded_tools: list[str] = Field(default_factory=list)
    tool_aliases: dict[str, str] = Field(default_factory=dict)  # real name -> the name the model sees
    extra_middleware: list[Literal[MIDDLEWARE]] = Field(default_factory=list)  # type: ignore[valid-type]
    excluded_middleware: list[Literal[MIDDLEWARE]] = Field(default_factory=list)  # type: ignore[valid-type]
    reasoning: dict[Literal[PHASES], Literal["on", "off"]] = Field(default_factory=dict)  # type: ignore[valid-type]
    sampling: Sampling = Field(default_factory=Sampling)
    context: ContextSettings = Field(default_factory=ContextSettings)
    tool_call: ToolCallSettings = Field(default_factory=ToolCallSettings)

    def middleware(self) -> list[str]:
        return [m for m in self.extra_middleware if m not in self.excluded_middleware]


def merge(base: HarnessProfile, over: HarnessProfile) -> HarnessProfile:
    b, o = base.model_dump(), over.model_dump()
    out: dict[str, Any] = {}
    for key, value in b.items():
        new = o[key]
        if isinstance(value, dict) and key in ("sampling", "context", "tool_call"):
            out[key] = {k: (new[k] if new[k] is not None else v) for k, v in value.items()}
        elif isinstance(value, dict):
            out[key] = {**value, **new}
        elif isinstance(value, list):
            out[key] = list(dict.fromkeys([*value, *new]))
        else:
            out[key] = new if new is not None else value
    return HarnessProfile.model_validate(out)


def path_for(key: str, root: Path = PROFILE_DIR) -> Path:
    return root / (key.replace(":", "__") + ".json")


def load_profile(key: str, root: Path = PROFILE_DIR) -> HarnessProfile | None:
    p = path_for(key, root)
    return HarnessProfile.model_validate_json(p.read_text()) if p.exists() else None


def resolve(key: str, root: Path = PROFILE_DIR) -> tuple[HarnessProfile, list[str]]:
    """``provider:model`` -> the merged profile and the files it came from, in order."""
    provider = key.split(":", 1)[0]
    profile = HarnessProfile()
    used: list[str] = []
    for k in dict.fromkeys([provider, key]):
        p = load_profile(k, root)
        if p is not None:
            profile, used = merge(profile, p), [*used, str(path_for(k, root))]
    return profile, used


def profile_sha(profile: HarnessProfile) -> str:
    return hashlib.sha256(json.dumps(profile.model_dump(), sort_keys=True).encode()).hexdigest()


NUMBER = re.compile(r"\d+(\.\d+)?")


def lint(profile: HarnessProfile) -> list[str]:
    """Reject text that patches particular cases: any number in prompt text or tool descriptions (a seed, a step,
    a setpoint or an alarm threshold written into the profile means it was fitted to specific runs)."""
    problems = []
    texts = {"system_prompt_suffix": profile.system_prompt_suffix or ""}
    texts.update({f"tool_description_overrides.{k}": v for k, v in profile.tool_description_overrides.items()})
    for where, text in texts.items():
        m = NUMBER.search(text)
        if m:
            problems.append(f"{where} contains the number {m.group(0)!r}: profiles must not encode seed-, step- or "
                            "plant-specific values")
    return problems


def classify_changes(profile: HarnessProfile) -> dict[str, list[str]]:
    """Mechanical changes teach the model to use the tools; domain changes add knowledge to the prompt and carry
    the overfitting risk."""
    mechanical, domain = [], []
    if profile.system_prompt_suffix:
        domain.append("system_prompt_suffix")
    for k in profile.tool_description_overrides:
        mechanical.append(f"tool_description_overrides.{k}")
    mechanical += [f"excluded_tools.{t}" for t in profile.excluded_tools]
    mechanical += [f"tool_aliases.{t}" for t in profile.tool_aliases]
    mechanical += [f"middleware.{m}" for m in profile.middleware()]
    mechanical += [f"reasoning.{p}" for p in profile.reasoning]
    for group in ("sampling", "context", "tool_call"):
        mechanical += [f"{group}.{k}" for k, v in getattr(profile, group).model_dump().items() if v is not None]
    return {"mechanical": mechanical, "domain": domain}
