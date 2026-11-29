"""Claiming, leases and fencing for backend C. NOT LangGraph: the checkpointer persists a thread's state but does
not decide which worker runs which thread, so this minimal task table does (same design as backend A, see
reports/t14-runtime/PLAN.md). Also the sink that counts deliveries, the fault switches and the event log the fault
runner reads.

Claiming: ``SELECT ... FOR UPDATE SKIP LOCKED`` picks a task no other worker is claiming, the claim bumps a fencing
token, and every later status write is conditional on that token, so a worker whose lease expired cannot finish
or park a task another worker has since claimed. LangGraph's own checkpoint writes carry no such token: a paused
worker that wakes up can still append checkpoints to the thread (see the report).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import psycopg

SCHEMA = """
create table if not exists lg_tasks (
  task_id text primary key, tenant text not null, seed int not null, status text not null default 'queued',
  lease_owner text, lease_expires_at timestamptz, fencing_token bigint not null default 0,
  attempts int not null default 0, next_run_at timestamptz not null default now(),
  approval_requested_at timestamptz, approval_ready_at timestamptz, approval_decision text,
  created_at timestamptz not null default now(), finished_at timestamptz, report_ok boolean);
create table if not exists lg_claims (task_id text, worker text, fencing_token bigint, prev_status text,
  claimed_at timestamptz not null default clock_timestamp());
create table if not exists lg_sink (id bigserial primary key, key text not null, logical text, task_id text,
  worker text,
  at timestamptz not null default clock_timestamp());
create table if not exists lg_effects (key text primary key, at timestamptz not null default clock_timestamp());
create table if not exists lg_faults (name text primary key, until timestamptz, value double precision);
create table if not exists lg_crashed (key text primary key, worker text,
  at timestamptz not null default clock_timestamp());
create table if not exists lg_events (kind text, task_id text, worker text,
  at timestamptz not null default clock_timestamp());
"""
RESET = "truncate lg_tasks, lg_claims, lg_sink, lg_effects, lg_faults, lg_crashed, lg_events"


@dataclass
class Claim:
    task_id: str
    seed: int
    token: int
    prev_status: str
    decision: str | None


def connect(dsn: str) -> psycopg.Connection[Any]:
    return psycopg.connect(dsn, autocommit=True)


def setup(conn: psycopg.Connection[Any], reset: bool = False) -> None:
    conn.execute(SCHEMA)
    if reset:
        conn.execute(RESET)


def enqueue(conn: psycopg.Connection[Any], tasks: list[tuple[str, str, int]]) -> None:
    """(task_id, tenant, seed) rows. Tenants are recorded only; row-level security (F7) is A's, not tested here."""
    with conn.cursor() as cur:
        cur.executemany("insert into lg_tasks (task_id, tenant, seed) values (%s, %s, %s)", tasks)


def claim(conn: psycopg.Connection[Any], worker: str, lease_s: float) -> Claim | None:
    """Take one runnable task: queued and due, running with an expired lease, or an approval that has arrived."""
    with conn.transaction():
        row = conn.execute(
            """select task_id, seed, status, approval_decision from lg_tasks
               where (status = 'queued' and next_run_at <= now())
                  or (status = 'running' and lease_expires_at < now())
                  or (status = 'waiting_approval' and approval_ready_at <= now())
               order by next_run_at, task_id for update skip locked limit 1""").fetchone()
        if row is None:
            return None
        task_id, seed, prev, decision = row
        token = _one(conn.execute(
            """update lg_tasks set status = 'running', lease_owner = %s,
                 lease_expires_at = now() + make_interval(secs => %s), fencing_token = fencing_token + 1,
                 attempts = attempts + 1 where task_id = %s returning fencing_token""",
            (worker, lease_s, task_id)).fetchone())
        conn.execute("insert into lg_claims (task_id, worker, fencing_token, prev_status) values (%s, %s, %s, %s)",
                     (task_id, worker, token, prev))
    return Claim(task_id, int(seed), int(token), str(prev), decision)


def heartbeat(conn: psycopg.Connection[Any], c: Claim, lease_s: float) -> bool:
    """Renew the lease; False means another worker holds the task now (our fencing token is stale)."""
    n = conn.execute("""update lg_tasks set lease_expires_at = now() + make_interval(secs => %s)
                        where task_id = %s and fencing_token = %s and status = 'running'""",
                     (lease_s, c.task_id, c.token)).rowcount
    return n == 1


def token_current(conn: psycopg.Connection[Any], c: Claim) -> bool:
    row = conn.execute("select fencing_token from lg_tasks where task_id = %s", (c.task_id,)).fetchone()
    return bool(row and int(row[0]) == c.token)


def finish(conn: psycopg.Connection[Any], c: Claim, report_ok: bool) -> bool:
    n = conn.execute("""update lg_tasks set status = 'done', lease_owner = null, finished_at = clock_timestamp(),
                        report_ok = %s where task_id = %s and fencing_token = %s""",
                     (report_ok, c.task_id, c.token)).rowcount
    return n == 1


def park(conn: psycopg.Connection[Any], c: Claim, wait_s: float, decision: str = "approve") -> bool:
    """Waiting for a human: no lease, no worker. The simulated approver decides ``wait_s`` later."""
    n = conn.execute(
        """update lg_tasks set status = 'waiting_approval', lease_owner = null, lease_expires_at = null,
             approval_requested_at = clock_timestamp(),
             approval_ready_at = clock_timestamp() + make_interval(secs => %s), approval_decision = %s
           where task_id = %s and fencing_token = %s""", (wait_s, decision, c.task_id, c.token)).rowcount
    return n == 1


def requeue(conn: psycopg.Connection[Any], c: Claim, delay_s: float) -> bool:
    n = conn.execute("""update lg_tasks set status = 'queued', lease_owner = null, lease_expires_at = null,
                        next_run_at = now() + make_interval(secs => %s) where task_id = %s and fencing_token = %s""",
                     (delay_s, c.task_id, c.token)).rowcount
    return n == 1


def deliver(conn: psycopg.Connection[Any], key: str, task_id: str, worker: str, logical: str | None = None) -> None:
    """The external system. Every delivery is logged (duplicates countable); the consumer applies each key once.
    ``logical`` is the effect the sender meant (the step's own key); it differs from ``key`` only in the F3 control,
    where the sender sends no stable key and so the consumer applies a resend as a new effect."""
    conn.execute("insert into lg_sink (key, task_id, worker, logical) values (%s, %s, %s, %s)",
                 (key, task_id, worker, logical or key))
    conn.execute("insert into lg_effects (key) values (%s) on conflict do nothing", (key,))


def storm_active(conn: psycopg.Connection[Any]) -> bool:
    row = conn.execute("select until > clock_timestamp() from lg_faults where name = 'storm'").fetchone()
    return bool(row and row[0])


def crash_once(conn: psycopg.Connection[Any], key: str, worker: str) -> bool:
    """True the first time a key is asked: the caller then dies (F3), and the key is never crashed on again."""
    return conn.execute("insert into lg_crashed (key, worker) values (%s, %s) on conflict do nothing",
                        (key, worker)).rowcount == 1


def event(conn: psycopg.Connection[Any], kind: str, task_id: str, worker: str) -> None:
    conn.execute("insert into lg_events (kind, task_id, worker) values (%s, %s, %s)", (kind, task_id, worker))


def open_count(conn: psycopg.Connection[Any]) -> int:
    return int(_one(conn.execute("select count(*) from lg_tasks where status <> 'done'").fetchone()))


def _one(row: Any) -> Any:
    assert row is not None
    return row[0]
