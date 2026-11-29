"""The T14 sink, backend-neutral: the outside world that side effects land in, and the fault switchboard.

    python -m horizon_bench.runtime_temporal.sink --port 8765 --db /tmp/t14-sink.sqlite

It stands for an SMS gateway, a work-order system, a door-lock service. Every delivery attempt is recorded with its
idempotency key, so duplicates are counted from what arrived, not from what a backend believes it sent. It applies
each key once (an idempotent receiver, as a payment API with idempotency keys does) and keeps the attempts apart,
so a report can say both "delivered twice" and "took effect once". It also records progress events from the
workers (activity start and end, approvals asked) and serves the fault switches the activities read.

Endpoints (JSON): POST /deliver, GET /delivered?key=, POST /progress, GET|POST /fault, GET /stats, GET /events.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse

SCHEMA = """
CREATE TABLE IF NOT EXISTS deliveries (id INTEGER PRIMARY KEY, key TEXT NOT NULL, task_id TEXT, tool TEXT,
    worker TEXT, ts REAL NOT NULL);
CREATE TABLE IF NOT EXISTS applied (key TEXT PRIMARY KEY, task_id TEXT, tool TEXT, ts REAL NOT NULL);
CREATE TABLE IF NOT EXISTS progress (id INTEGER PRIMARY KEY, task_id TEXT, step INTEGER, kind TEXT, worker TEXT,
    attempt INTEGER, ts REAL NOT NULL);
"""


class Sink:
    def __init__(self, path: str) -> None:
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.db.executescript(SCHEMA)
        self.lock = threading.Lock()
        self.fault: dict[str, Any] = {}

    def deliver(self, body: dict[str, Any]) -> dict[str, Any]:
        now = time.time()
        with self.lock:
            self.db.execute("INSERT INTO deliveries (key, task_id, tool, worker, ts) VALUES (?, ?, ?, ?, ?)",
                            (body["key"], body.get("task_id"), body.get("tool"), body.get("worker"), now))
            cur = self.db.execute("INSERT OR IGNORE INTO applied (key, task_id, tool, ts) VALUES (?, ?, ?, ?)",
                                  (body["key"], body.get("task_id"), body.get("tool"), now))
        return {"applied": cur.rowcount == 1}

    def delivered(self, key: str) -> dict[str, Any]:
        with self.lock:
            row = self.db.execute("SELECT 1 FROM applied WHERE key = ?", (key,)).fetchone()
        return {"delivered": row is not None}

    def progress(self, body: dict[str, Any]) -> dict[str, Any]:
        with self.lock:
            self.db.execute("INSERT INTO progress (task_id, step, kind, worker, attempt, ts) VALUES (?, ?, ?, ?, ?, ?)",
                            (body.get("task_id"), body.get("step"), body.get("kind"), body.get("worker"),
                             body.get("attempt"), body.get("ts") or time.time()))
        return {"ok": True}

    def stats(self) -> dict[str, Any]:
        with self.lock:
            attempts = self.db.execute("SELECT COUNT(*) FROM deliveries").fetchone()[0]
            applied = self.db.execute("SELECT COUNT(*) FROM applied").fetchone()[0]
            dup_keys = self.db.execute(
                "SELECT COUNT(*) FROM (SELECT key FROM deliveries GROUP BY key HAVING COUNT(*) > 1)").fetchone()[0]
            extra = self.db.execute(
                "SELECT COALESCE(SUM(n - 1), 0) FROM (SELECT COUNT(*) AS n FROM deliveries GROUP BY key)").fetchone()[0]
        return {"delivery_attempts": attempts, "applied": applied, "keys_delivered_more_than_once": dup_keys,
                "extra_deliveries": extra}

    def events(self, since: float) -> list[dict[str, Any]]:
        with self.lock:
            rows = self.db.execute("SELECT task_id, step, kind, worker, attempt, ts FROM progress WHERE ts >= ? "
                                   "ORDER BY ts", (since,)).fetchall()
        return [dict(zip(("task_id", "step", "kind", "worker", "attempt", "ts"), r, strict=True)) for r in rows]

    def applied_keys(self) -> list[str]:
        with self.lock:
            return [r[0] for r in self.db.execute("SELECT key FROM applied").fetchall()]


def handler(sink: Sink) -> type[BaseHTTPRequestHandler]:
    class H(BaseHTTPRequestHandler):
        def log_message(self, *args: Any) -> None:  # quiet
            return

        def _send(self, obj: Any) -> None:
            data = json.dumps(obj).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _body(self) -> dict[str, Any]:
            n = int(self.headers.get("Content-Length", "0"))
            return json.loads(self.rfile.read(n) or b"{}")

        def do_GET(self) -> None:
            url = urlparse(self.path)
            q = parse_qs(url.query)
            if url.path == "/delivered":
                self._send(sink.delivered(q["key"][0]))
            elif url.path == "/fault":
                self._send(sink.fault)
            elif url.path == "/stats":
                self._send(sink.stats())
            elif url.path == "/events":
                self._send(sink.events(float(q.get("since", ["0"])[0])))
            elif url.path == "/applied":
                self._send(sink.applied_keys())
            else:
                self.send_error(404)

        def do_POST(self) -> None:
            url = urlparse(self.path)
            body = self._body()
            if url.path == "/deliver":
                self._send(sink.deliver(body))
            elif url.path == "/progress":
                self._send(sink.progress(body))
            elif url.path == "/fault":
                sink.fault = body
                self._send(sink.fault)
            else:
                self.send_error(404)

    return H


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--db", default="/tmp/t14-sink.sqlite")
    args = ap.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), handler(Sink(args.db)))
    server.serve_forever()


if __name__ == "__main__":
    main()
