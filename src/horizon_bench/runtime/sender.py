"""The outbox sender: delivers pending side effects to the sink, each with its idempotency key.

It locks a batch of pending rows (``FOR UPDATE SKIP LOCKED``, so several senders can run), posts each, and marks
the batch sent in the same transaction. A sender killed after a post but before the commit leaves those rows
pending; the next sender posts them again with the same keys (at-least-once delivery) and the receiver applies a
key once. ``HB_RT_SENDER_CRASH_AFTER_POST=n`` exits right after the n-th post (the fault suite's F3).
"""

from __future__ import annotations

import argparse
import contextlib
import os
import signal
import time
from typing import Any

import httpx
import psycopg

from horizon_bench.runtime.db import connect

CRASH_AFTER_POST = "HB_RT_SENDER_CRASH_AFTER_POST"


def run(dsn: str, sink_url: str, batch: int = 20, poll_s: float = 0.05) -> None:
    crash_at = int(os.environ.get(CRASH_AFTER_POST, "0") or 0)
    posted = 0
    stopping = False

    def stop(*_: Any) -> None:
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGTERM, stop)
    client = httpx.Client(timeout=5)
    conn: psycopg.Connection[Any] | None = None
    while not stopping:
        try:
            if conn is None or conn.closed:
                conn = connect(dsn)
            with conn.cursor() as cur:
                rows = cur.execute("SELECT id, idempotency_key, payload FROM outbox WHERE status = 'pending' AND "
                                   "next_attempt_at <= clock_timestamp() ORDER BY id LIMIT %s FOR UPDATE SKIP LOCKED",
                                   (batch,)).fetchall()
                sent = []
                for oid, key, payload in rows:
                    try:
                        r = client.post(sink_url.rstrip("/") + "/sink", json={"key": key, **payload})
                        r.raise_for_status()
                        sent.append(oid)
                    except httpx.HTTPError:
                        cur.execute("UPDATE outbox SET attempts = attempts + 1, next_attempt_at = clock_timestamp() "
                                    "+ interval '0.5 second' WHERE id = %s", (oid,))
                    posted += 1
                    if crash_at and posted >= crash_at:
                        os._exit(137)  # crashed after delivering, before marking it sent
                if sent:
                    cur.execute("UPDATE outbox SET status = 'sent', attempts = attempts + 1, "
                                "sent_at = clock_timestamp() WHERE id = ANY(%s)", (sent,))
            conn.commit()
            if not rows:
                time.sleep(poll_s)
        except (psycopg.OperationalError, psycopg.InterfaceError):  # connection lost: reconnect, rows stay pending
            if conn is not None:
                with contextlib.suppress(psycopg.Error):
                    conn.close()
            conn = None
            time.sleep(0.2)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dsn", default=os.environ.get("HB_PG_DSN"))
    ap.add_argument("--sink-url", required=True)
    args = ap.parse_args()
    run(args.dsn, args.sink_url)


if __name__ == "__main__":
    main()
