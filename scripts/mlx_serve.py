"""mlx_lm.server for the SFT study, with two changes (reports/sft-loop/README.md).

    ~/code/hb-sft-venv/bin/python scripts/mlx_serve.py 1 --model ~/models/Qwen3-1.7B-mlx-4bit --port 8092 \\
        [--adapter-path ~/.horizon-bench/sft/adapter]      # first argument: buffer-cache cap in GB

1. A cap on MLX's buffer cache.
2. A tool call whose JSON does not parse no longer kills the request. mlx_lm 0.29.1 calls json.loads on the text
   inside <tool_call> tags and lets the error escape, so the client gets a dropped connection, and after three of
   those the harness aborts the shift as an infrastructure error. Here the call is passed on with its raw text as the
   arguments, so the harness answers "malformed tool call" and the step counts against the model, as it would on any
   other API.
"""
import re
import sys
import types
import json as _json

import mlx.core as mx

lim = int(float(sys.argv.pop(1)) * 1024**3)
(getattr(mx, "set_cache_limit", None) or mx.metal.set_cache_limit)(lim)

import mlx_lm.server as srv  # noqa: E402


def _loads(s, *a, **k):
    try:
        return _json.loads(s, *a, **k)
    except _json.JSONDecodeError:
        if sys._getframe(1).f_code.co_name != "parse_function":
            raise
        m = re.search(r'"name"\s*:\s*"([^"]+)"', s)
        return {"name": m.group(1) if m else "malformed_tool_call", "arguments": s.strip()}


shim = types.ModuleType("json")
shim.__dict__.update({k: getattr(_json, k) for k in dir(_json) if not k.startswith("__")})
shim.loads = _loads
srv.json = shim
sys.argv = ["mlx_lm.server"] + sys.argv[1:]
srv.main()
