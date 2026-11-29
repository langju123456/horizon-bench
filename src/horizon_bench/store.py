"""SQLite persistence: one transaction per step writes the step record and a full checkpoint,
so a process killed at any point resumes from the last completed step."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from horizon_bench.spec import RunSpec

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    run_id TEXT PRIMARY KEY, batch TEXT NOT NULL, spec TEXT NOT NULL,
    status TEXT NOT NULL, verdict TEXT
);
CREATE TABLE IF NOT EXISTS steps (
    run_id TEXT NOT NULL, step INTEGER NOT NULL, record TEXT NOT NULL, PRIMARY KEY (run_id, step)
);
CREATE TABLE IF NOT EXISTS checkpoints (run_id TEXT PRIMARY KEY, step INTEGER NOT NULL, state TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS session_events (
    run_id TEXT NOT NULL, step INTEGER NOT NULL, idx INTEGER NOT NULL, event TEXT NOT NULL,
    PRIMARY KEY (run_id, step, idx)
);
CREATE TRIGGER IF NOT EXISTS session_events_append_only BEFORE UPDATE ON session_events
BEGIN SELECT RAISE(ABORT, 'session_events is append-only'); END;
"""


class StaleWriter(RuntimeError):
    """Another process advanced this run's checkpoint; this writer's step is not saved."""


class Store:
    def __init__(self, path: str | Path) -> None:
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        # Several `hb run` processes may share one store (one per experiment cell). Every write transaction starts
        # with a write, so a writer that finds the lock taken waits here (up to 60 s) instead of failing.
        self.db = sqlite3.connect(str(path), timeout=60)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=NORMAL")
        self.db.executescript(SCHEMA)

    def create_run(self, spec: RunSpec, overwrite: bool = False) -> None:
        with self.db:
            if overwrite:
                for table in ("runs", "steps", "checkpoints", "session_events"):
                    self.db.execute(f"DELETE FROM {table} WHERE run_id = ?", (spec.run_id,))
            self.db.execute("INSERT INTO runs (run_id, batch, spec, status) VALUES (?, ?, ?, 'running')",
                            (spec.run_id, spec.batch, spec.model_dump_json()))

    def save_step(self, run_id: str, record: dict[str, Any], checkpoint: dict[str, Any],
                  events: list[dict[str, Any]] | None = None) -> None:
        """One transaction: the step record, the session events of that step and the checkpoint. A process killed
        anywhere leaves either all three or none, so a resumed run never re-logs or skips an event."""
        with self.db:
            # Fence first, as the transaction's first write (it takes the write lock): the checkpoint must still be
            # the step before this one. A second process running the same run (two lanes resuming one
            # interrupted run) finds it moved on and stops here, before it can overwrite a step.
            step = int(record["step"])
            if step == 0:  # plain INSERT: a checkpoint already there means someone else has started this run
                try:
                    self.db.execute("INSERT INTO checkpoints VALUES (?, ?, ?)",
                                    (run_id, step, json.dumps(checkpoint)))
                except sqlite3.IntegrityError as e:
                    raise StaleWriter(f"{run_id}: another process has already saved step 0") from e
            elif self.db.execute("UPDATE checkpoints SET step = ?, state = ? WHERE run_id = ? AND step = ?",
                                 (step, json.dumps(checkpoint), run_id, step - 1)).rowcount != 1:
                raise StaleWriter(f"{run_id}: the checkpoint is no longer at step {step - 1}; another process is "
                                  "running this run")
            self.db.execute("INSERT OR REPLACE INTO steps VALUES (?, ?, ?)",
                            (run_id, record["step"], json.dumps(record)))
            # plain INSERT: an event logged twice is a bug, and the primary key turns it into an error
            self.db.executemany("INSERT INTO session_events VALUES (?, ?, ?, ?)",
                                [(run_id, record["step"], i, json.dumps(e, ensure_ascii=False))
                                 for i, e in enumerate(events or [])])

    def events(self, run_id: str, upto_step: int | None = None) -> list[tuple[int, dict[str, Any]]]:
        sql = "SELECT step, event FROM session_events WHERE run_id = ?"
        params: tuple[Any, ...] = (run_id,)
        if upto_step is not None:
            sql += " AND step <= ?"
            params += (upto_step,)
        rows = self.db.execute(sql + " ORDER BY step, idx", params)
        return [(int(step), json.loads(e)) for step, e in rows]

    def finish_run(self, run_id: str, verdict: dict[str, Any]) -> None:
        with self.db:
            self.db.execute("UPDATE runs SET status = 'done', verdict = ? WHERE run_id = ?",
                            (json.dumps(verdict), run_id))

    def spec(self, run_id: str) -> RunSpec:
        row = self.db.execute("SELECT spec FROM runs WHERE run_id = ?", (run_id,)).fetchone()
        if row is None:
            raise KeyError(f"no run {run_id!r}")
        return RunSpec.model_validate_json(row[0])

    def status(self, run_id: str) -> str | None:
        row = self.db.execute("SELECT status FROM runs WHERE run_id = ?", (run_id,)).fetchone()
        return None if row is None else str(row[0])

    def verdict(self, run_id: str) -> dict[str, Any] | None:
        row = self.db.execute("SELECT verdict FROM runs WHERE run_id = ?", (run_id,)).fetchone()
        return json.loads(row[0]) if row and row[0] else None

    def checkpoint(self, run_id: str) -> dict[str, Any] | None:
        row = self.db.execute("SELECT state FROM checkpoints WHERE run_id = ?", (run_id,)).fetchone()
        return json.loads(row[0]) if row else None

    def records(self, run_id: str) -> list[dict[str, Any]]:
        rows = self.db.execute("SELECT record FROM steps WHERE run_id = ? ORDER BY step", (run_id,))
        return [json.loads(r[0]) for r in rows]

    def spend(self, prefix: str) -> tuple[float, int]:
        """Money already spent by every run whose batch starts with prefix, finished or not: the sum of the cost of
        each stored step. A run started again with --overwrite loses its old steps, so this undercounts it."""
        like = prefix.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        rows = self.db.execute(
            "SELECT s.record FROM steps s JOIN runs r ON r.run_id = s.run_id WHERE r.batch LIKE ? ESCAPE '\\'",
            (like,))
        total = sum(float(json.loads(rec).get("cost_usd") or 0.0) for (rec,) in rows)
        runs = self.db.execute("SELECT COUNT(*) FROM runs WHERE batch LIKE ? ESCAPE '\\'", (like,)).fetchone()[0]
        return total, int(runs)

    def runs(self, batches: list[str]) -> list[tuple[RunSpec, dict[str, Any]]]:
        marks = ",".join("?" * len(batches))
        rows = self.db.execute(
            f"SELECT spec, verdict FROM runs WHERE status = 'done' AND batch IN ({marks}) ORDER BY run_id",
            batches)
        return [(RunSpec.model_validate_json(s), json.loads(v)) for s, v in rows]
