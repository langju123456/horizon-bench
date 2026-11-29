"""Connections, roles and the schema. ``HB_PG_DSN`` is the admin DSN; workers connect as ``hb_app``."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import psycopg

APP_ROLE = "hb_app"
SCHEMA = Path(__file__).with_name("schema.sql")
APP_GRANTS = """
GRANT USAGE ON SCHEMA public TO hb_app;
GRANT SELECT, INSERT, UPDATE ON tasks, task_steps, task_events, task_snapshots, approvals, outbox, quotas TO hb_app;
GRANT SELECT, INSERT ON stale_writes, audit_log TO hb_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON rooms, bills TO hb_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO hb_app;
"""
SESSION = ("SET idle_in_transaction_session_timeout = '2s'; "  # a paused worker cannot hold row locks forever
           "SET statement_timeout = '10s'")


def admin_dsn() -> str | None:
    return os.environ.get("HB_PG_DSN")


def app_dsn(dsn: str) -> str:
    """The same server and database, as the unprivileged app role (no superuser, so RLS applies)."""
    if re.search(r"\buser=\S+", dsn):
        return re.sub(r"\buser=\S+", f"user={APP_ROLE}", dsn)
    return dsn + f" user={APP_ROLE}"


def connect(dsn: str, app: bool = True, **kw: Any) -> psycopg.Connection[Any]:
    conn = psycopg.connect(app_dsn(dsn) if app else dsn, **kw)
    if app:
        with conn.cursor() as cur:
            cur.execute(SESSION)
        conn.commit()
    return conn


def migrate(dsn: str) -> None:
    """Drop and recreate everything (a test database): the schema, the app role and its grants."""
    with psycopg.connect(dsn, autocommit=True) as conn:
        conn.execute("DROP SCHEMA IF EXISTS public CASCADE")
        conn.execute("CREATE SCHEMA public")
        exists = conn.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (APP_ROLE,)).fetchone()
        if not exists:
            conn.execute(f"CREATE ROLE {APP_ROLE} LOGIN NOSUPERUSER NOBYPASSRLS")
        conn.execute(SCHEMA.read_text())
        conn.execute(APP_GRANTS)
