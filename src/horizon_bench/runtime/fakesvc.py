"""The fake model service and the side-effect sink, one small HTTP process shared by both backends.

* ``POST /model``: one model call. Sleeps a latency drawn from the measured Flash distribution (T18: median about
  1.1 s), divided by ``--scale``; answers 429, or never answers before the client times out, while ``/control`` says
  so. Backends call it once per agent step before the (scripted) decision.
* ``POST /sink``: one delivery of a side effect, with its idempotency key. Every delivery is recorded. A receiver
  applies a key once, so ``effects`` counts distinct keys; ``duplicate_deliveries`` counts resends of a key
  (at-least-once delivery, harmless); ``logical_duplicates`` counts the same action (task, step, tool, args)
  applied under different keys (a real duplicate: a second SMS, a second work order).
* ``POST /control`` ``{"mode": "ok"|"rate_limit"|"timeout", "seconds": s}``; ``GET /stats``; ``POST /reset``.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

MEDIAN_S, SIGMA = 1.1, 0.35  # lognormal fit to the T18 Flash call latencies (0.7-2.5 s, median ~1.1 s)


class State:
    def __init__(self, scale: float) -> None:
        self.scale = scale
        self.lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        self.mode, self.until = "ok", 0.0
        self.calls = self.rate_limited = self.timed_out = 0
        self.deliveries: list[dict[str, Any]] = []

    def current_mode(self) -> str:
        return self.mode if time.time() < self.until else "ok"

    def stats(self) -> dict[str, Any]:
        with self.lock:
            keys: dict[str, int] = {}
            actions: dict[str, set[str]] = {}
            for d in self.deliveries:
                keys[d["key"]] = keys.get(d["key"], 0) + 1
                ident = json.dumps([d.get("task_id"), d.get("step"), d.get("tool"), d.get("args")], sort_keys=True)
                actions.setdefault(ident, set()).add(d["key"])
            return {"model_calls": self.calls, "rate_limited": self.rate_limited, "timed_out": self.timed_out,
                    "deliveries": len(self.deliveries), "effects": len(keys),
                    "duplicate_deliveries": sum(n - 1 for n in keys.values()),
                    "logical_duplicates": sum(len(k) - 1 for k in actions.values()),
                    "by_task": _count(d.get("task_id") for d in self.deliveries)}


def _count(xs: Any) -> dict[str, int]:
    out: dict[str, int] = {}
    for x in xs:
        out[str(x)] = out.get(str(x), 0) + 1
    return out


def make_handler(state: State) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a: Any) -> None:
            pass

        def _send(self, code: int, body: dict[str, Any]) -> None:
            data = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _body(self) -> dict[str, Any]:
            n = int(self.headers.get("Content-Length") or 0)
            return json.loads(self.rfile.read(n) or b"{}")

        def do_GET(self) -> None:
            if self.path == "/stats":
                self._send(200, state.stats())
            else:
                self._send(404, {})

        def do_POST(self) -> None:
            body = self._body()
            if self.path == "/model":
                mode = state.current_mode()
                with state.lock:
                    state.calls += 1
                if mode == "rate_limit":
                    with state.lock:
                        state.rate_limited += 1
                    self._send(429, {"error": "rate limited"})
                    return
                if mode == "timeout":
                    with state.lock:
                        state.timed_out += 1
                    time.sleep(30)  # longer than any client timeout
                    self._send(504, {"error": "timeout"})
                    return
                latency = math.exp(math.log(MEDIAN_S) + SIGMA * random.gauss(0, 1)) / state.scale
                time.sleep(latency)
                self._send(200, {"latency_s": latency})
            elif self.path == "/sink":
                with state.lock:
                    state.deliveries.append({**body, "at": time.time()})
                self._send(200, {"ok": True})
            elif self.path == "/control":
                with state.lock:
                    state.mode, state.until = body.get("mode", "ok"), time.time() + float(body.get("seconds", 0))
                self._send(200, {"mode": state.mode})
            elif self.path == "/reset":
                with state.lock:
                    state.reset()
                self._send(200, {})
            else:
                self._send(404, {})

    return Handler


def serve(port: int, scale: float) -> None:
    ThreadingHTTPServer.daemon_threads = True
    ThreadingHTTPServer(("127.0.0.1", port), make_handler(State(scale))).serve_forever()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--scale", type=float, default=10.0, help="divide the measured latency by this")
    args = ap.parse_args()
    serve(args.port, args.scale)


if __name__ == "__main__":
    main()
