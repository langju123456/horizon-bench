"""A backend-C worker process: claim a task from our table, run its LangGraph thread, release it.

Per claim: a thread with no checkpoint starts from the initial state; a thread with checkpoints resumes with
``invoke(None)`` (LangGraph re-runs the node that was in flight); a task coming back from ``waiting_approval``
resumes with ``Command(resume=decision)``. ``__interrupt__`` in the result parks the task (no lease, no worker);
``done`` finishes it. Every status write is fenced by our token; a lost lease stops the run at the next guard.
"""

from __future__ import annotations

import argparse
import os
import signal
import sys
import threading
import time
from typing import Any

import psycopg
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.types import Command
from psycopg.rows import dict_row

from horizon_bench.runtime_langgraph import queue
from horizon_bench.runtime_langgraph.graph import LeaseLost, Runtime, build
from horizon_bench.runtime_langgraph.workload import ModelTimeout, RateLimited, initial_state

RECURSION_LIMIT = 400  # super-steps per invoke; a shift is about 3 per tool call, about 50 in all


def saver_conn(dsn: str) -> psycopg.Connection[Any]:
    return psycopg.connect(dsn, autocommit=True, prepare_threshold=0, row_factory=dict_row)


def setup(dsn: str, reset: bool = False) -> None:
    with saver_conn(dsn) as c:
        PostgresSaver(c).setup()
        if reset:
            c.execute("truncate checkpoints, checkpoint_writes, checkpoint_blobs")
    with queue.connect(dsn) as c:
        queue.setup(c, reset)


class Heartbeat(threading.Thread):
    """Renews the lease on its own connection; sets ``lost`` when the token is stale."""

    def __init__(self, dsn: str, claim: queue.Claim, lease_s: float, every_s: float) -> None:
        super().__init__(daemon=True)
        self.conn = queue.connect(dsn)
        self.claim, self.lease_s, self.every_s = claim, lease_s, every_s
        self.stop, self.lost = threading.Event(), threading.Event()

    def run(self) -> None:
        while not self.stop.wait(self.every_s):
            try:
                if not queue.heartbeat(self.conn, self.claim, self.lease_s):
                    self.lost.set()
                    return
            except psycopg.Error:
                pass  # the lease simply runs down; another worker takes over
        self.conn.close()


def run_one(app: Any, rt: Runtime, c: queue.Claim, *, approval_wait_s: float, durability: str,
            requeue_s: float = 1.0) -> str:
    """Run one claimed task until it finishes, parks or fails; returns what happened."""
    rt.claim = c
    config = {"configurable": {"thread_id": c.task_id, "rt": rt}, "recursion_limit": RECURSION_LIMIT}
    snap = app.get_state(config)
    inp: Any
    if c.prev_status == "waiting_approval":
        inp = Command(resume=c.decision or "approve")
    elif not snap.values:
        inp = initial_state(c.task_id, c.seed)
    elif not snap.next and snap.values.get("done"):  # the last checkpoint is final: a crash before finish()
        _fenced(rt, c, queue.finish(rt.conn, c, snap.values.get("report") is not None), "finish-late")
        return "finished-late"
    else:
        if not snap.next:
            # Not final, yet ``next`` is empty: the node finished and its writes were saved, but we died before the
            # step's checkpoint. invoke(None) applies those writes and goes on. (Treating this as "finished" lost
            # a task in an early F6 run.)
            queue.event(rt.conn, "resume-from-pending-writes", c.task_id, rt.worker)
        inp = None
    try:
        out = app.invoke(inp, config, durability=durability)
    except LeaseLost:
        queue.event(rt.conn, "lease-lost", c.task_id, rt.worker)
        return "lease-lost"
    except (RateLimited, ModelTimeout):
        _fenced(rt, c, queue.requeue(rt.conn, c, requeue_s), "requeue")
        return "requeued"
    if "__interrupt__" in out:
        _fenced(rt, c, queue.park(rt.conn, c, approval_wait_s), "park")
        return "parked"
    _fenced(rt, c, queue.finish(rt.conn, c, out.get("report") is not None), "finish")
    return "done"


def _fenced(rt: Runtime, c: queue.Claim, accepted: bool, what: str) -> None:
    queue.event(rt.conn, what if accepted else f"stale-{what}-rejected", c.task_id, rt.worker)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="T14 backend C worker (LangGraph)")
    ap.add_argument("--name", required=True)
    ap.add_argument("--lease", type=float, default=3.0)
    ap.add_argument("--heartbeat", type=float, default=1.0)
    ap.add_argument("--approval-wait", type=float, default=0.2)
    ap.add_argument("--crash-prob", type=float, default=0.0)
    ap.add_argument("--durability", default="sync", choices=("sync", "async", "exit"))
    ap.add_argument("--no-fence-check", action="store_true")
    ap.add_argument("--no-idem-key", action="store_true", help="F3 control: a fresh key on every delivery")
    ap.add_argument("--exit-when-idle", action="store_true")
    a = ap.parse_args(argv)
    dsn = os.environ["HB_PG_DSN"]
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    app = build().compile(checkpointer=PostgresSaver(saver_conn(dsn)))
    rt = Runtime(dsn, a.name, a.crash_prob, fence_check=not a.no_fence_check, idem_key=not a.no_idem_key)
    qconn = queue.connect(dsn)
    while True:
        c = queue.claim(qconn, a.name, a.lease)
        if c is None:
            if a.exit_when_idle and queue.open_count(qconn) == 0:
                return 0
            time.sleep(0.05)
            continue
        hb = Heartbeat(dsn, c, a.lease, a.heartbeat)
        hb.start()
        try:
            run_one(app, rt, c, approval_wait_s=a.approval_wait, durability=a.durability)
        finally:
            hb.stop.set()


if __name__ == "__main__":
    raise SystemExit(main())
