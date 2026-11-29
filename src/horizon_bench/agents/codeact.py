"""Code actions (CodeAct): the model writes a short Python program instead of one JSON tool call.

Wang et al., "Executable Code Actions Elicit Better LLM Agents" (ICML 2024): a program can chain tool calls with
loops, variables and arithmetic in one model turn. Here the plant's clock does not change: every tool function the
program calls is one plant step, exactly as a JSON call is, so the two action formats are compared on the same
time budget; what code saves is model round trips, not steps.

How a program runs, step by step, without threads: the program is executed from the start at every step with the
results of its earlier calls fed back from a list; at the first call that has no recorded result the execution
stops and that call becomes this step's action. Its result is appended to the list at the next step and the
program runs again. Same code + same results = same path (the sandbox has no clock, randomness or I/O), so the
list is all the state there is: it goes into the checkpoint, and a resumed run continues the program where it was.

The sandbox is a restricted interpreter, not a security boundary: no imports, no names or attributes starting
with an underscore, a small set of builtins, a cap on executed lines and on tool calls per program. A real
deployment runs model code in a container (smolagents' LocalPythonExecutor makes the same kind of checks
before its docs send you to E2B or Docker).
"""

from __future__ import annotations

import ast
import io
import sys
from contextlib import redirect_stdout
from dataclasses import dataclass, field
from typing import Any

MAX_CALLS = 10  # tool calls in one program; the program is stopped at the next one
MAX_LINES = 50_000  # executed lines per run of a program (an endless loop without tool calls)
SAFE_BUILTINS = {name: __builtins__[name] if isinstance(__builtins__, dict) else getattr(__builtins__, name)
                 for name in ("abs", "all", "any", "bool", "dict", "enumerate", "float", "int", "isinstance", "len",
                          "list", "max", "min", "print", "range", "reversed", "round", "set", "sorted", "str", "sum",
                          "tuple", "zip", "Exception", "KeyError", "ValueError", "TypeError")}
CODE_TOOL = "python"


def shape(schema: Any, defs: dict[str, Any] | None = None, depth: int = 0) -> str:
    """A JSON schema as a compact type: {events: [{type: a|b, step: int}], status: x|y, summary?: str}."""
    if not isinstance(schema, dict) or depth > 6:
        return "any"
    defs = defs or {}
    ref = schema.get("$ref")
    if isinstance(ref, str) and ref.split("/")[-1] in defs:
        return shape(defs[ref.split("/")[-1]], defs, depth + 1)
    if "enum" in schema:
        return "|".join(json_literal(v) for v in schema["enum"])
    if "const" in schema:
        return json_literal(schema["const"])
    for key in ("anyOf", "oneOf"):
        if isinstance(schema.get(key), list):
            return " or ".join(shape(s, defs, depth + 1) for s in schema[key])
    kind = schema.get("type")
    if kind == "object" or "properties" in schema:
        props = schema.get("properties") or {}
        required = set(schema.get("required") or [])
        inner = ", ".join(f"{k}{'' if k in required else '?'}: {shape(v, defs, depth + 1)}" for k, v in props.items())
        return "{" + inner + "}" if props else "dict"
    if kind == "array":
        return "[" + shape(schema.get("items"), defs, depth + 1) + "]"
    return {"integer": "int", "number": "float", "string": "str", "boolean": "bool", "null": "None"}.get(
        str(kind), "any")


def json_literal(v: Any) -> str:
    return v if isinstance(v, str) else repr(v)


def code_tool(tools: list[dict[str, Any]], max_calls: int = MAX_CALLS,
              schema: bool = False) -> tuple[dict[str, Any], dict[str, list[str]]]:
    """The one tool a code-action model sees, and each environment tool's parameter names in order.

    schema=True (T16 round three) writes each parameter's type into the signature, nested objects and enums
    included, the way JSON mode's tool schema tells the model what an argument must look like. Without it the
    model sees names only, and T16 found Flash sending finish a string report it could not parse."""
    params: dict[str, list[str]] = {}
    lines = []
    for t in tools:
        fn = t["function"]
        ps = fn.get("parameters") or {}
        names = list(ps.get("properties", {}))
        params[fn["name"]] = names
        if schema:
            required = set(ps.get("required") or [])
            args = ", ".join(f"{k}{'' if k in required else '?'}: {shape(v, ps.get('$defs'))}"
                             for k, v in ps.get("properties", {}).items())
            lines.append(f"- {fn['name']}({args}): {fn.get('description', '')}")
        else:
            lines.append(f"- {fn['name']}({', '.join(names)}): {fn.get('description', '')}")
    desc = ("Run a short Python program against the plant. These functions are defined; each call is one plant "
            "step and returns the same dict a tool call returns:\n" + "\n".join(lines) +
            f"\nAt most {max_calls} function calls per program. No imports; print() output and every call's result "
            "come back to you when the program ends.")
    spec = {"type": "function", "function": {"name": CODE_TOOL, "description": desc, "parameters": {
        "type": "object", "properties": {"code": {"type": "string", "description": "Python source"}},
        "required": ["code"]}}}
    return spec, params


CODE_NOTE = ("\nYou act by writing Python: call the python tool with a program. Inside it the plant tools are "
             "plain functions, e.g. t = read_sensor(name='temp'); if t['value'] > 182: set_coolant(pct=60). Each "
             "function call takes one step, as a tool call would; a program may make several calls, use loops, "
             "variables and arithmetic. When it ends you see what it printed and each call's result, then you "
             "write the next program.")


PREEMPT_NOTE = ("\nIf a harness notice or a new alarm arrives while your program runs, the harness stops the "
                "program after that call (unless its next call acknowledges that alarm) and shows you the results "
                "so far with \"interrupted\"; the calls after it did not run. Then write the next program.")


def alarm_ids(result: Any) -> list[str]:
    """Alarm ids in a tool result: entries with an id and a code, bare or inside the rich {"value": ...} envelope."""
    value = result.get("value") if isinstance(result, dict) and "value" in result else result
    items = value if isinstance(value, list) else []
    return [str(a["id"]) for a in items if isinstance(a, dict) and "id" in a and "code" in a]


def check(code: str) -> str | None:
    """Reject what the sandbox does not allow, before anything runs."""
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return f"SyntaxError: {e.msg} (line {e.lineno})"
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom, ast.Global, ast.Nonlocal)):
            return f"{type(node).__name__} is not allowed"
        if isinstance(node, ast.Attribute) and node.attr.startswith("_"):
            return f"attribute {node.attr!r} is not allowed"
        if isinstance(node, ast.Name) and node.id.startswith("_"):
            return f"name {node.id!r} is not allowed"
    return None


class _Pause(Exception):
    def __init__(self, tool: str, args: dict[str, Any]) -> None:
        self.tool, self.call_args = tool, args


class _Limit(Exception):
    pass


@dataclass
class Outcome:
    """Either the next call to make (tool set) or the end of the program."""

    tool: str | None = None
    args: dict[str, Any] = field(default_factory=dict)
    printed: str = ""
    error: str | None = None
    calls: int = 0


def run(code: str, params: dict[str, list[str]], results: list[Any], max_calls: int = MAX_CALLS) -> Outcome:
    """Execute the program from the start, answering its first len(results) calls from `results`."""
    problem = check(code)
    if problem:
        return Outcome(error=problem)
    made = 0

    def proxy(name: str) -> Any:
        def call(*args: Any, **kwargs: Any) -> Any:
            nonlocal made
            if made >= max_calls:
                raise _Limit
            names = params[name]
            if len(args) > len(names):
                raise TypeError(f"{name}() takes at most {len(names)} arguments")
            bound = {**dict(zip(names, args, strict=False)), **kwargs}
            if made < len(results):
                made += 1
                return results[made - 1]
            raise _Pause(name, bound)
        return call

    env: dict[str, Any] = {"__builtins__": SAFE_BUILTINS, **{n: proxy(n) for n in params}}
    lines = 0

    def tracer(frame: Any, event: str, arg: Any) -> Any:
        nonlocal lines
        if event == "line":
            lines += 1
            if lines > MAX_LINES:
                raise TimeoutError(f"stopped after {MAX_LINES} lines without finishing")
        return tracer

    out = io.StringIO()
    old = sys.gettrace()
    try:
        with redirect_stdout(out):
            sys.settrace(tracer)
            try:
                exec(compile(code, "<program>", "exec"), env)
            finally:
                sys.settrace(old)
    except _Pause as p:
        return Outcome(tool=p.tool, args=p.call_args, printed=out.getvalue(), calls=made)
    except _Limit:
        return Outcome(printed=out.getvalue(), error=f"stopped: the call limit ({max_calls}) was reached",
                       calls=made)
    except Exception as e:  # the program's own error ends it; the model sees it
        return Outcome(printed=out.getvalue(), error=f"{type(e).__name__}: {e}", calls=made)
    return Outcome(printed=out.getvalue(), calls=made)
