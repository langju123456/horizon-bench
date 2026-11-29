# T14 runtime: one durable agent runtime on Postgres, tested by fault injection, against Temporal (committed before any run)

**Why**: horizon-bench runs agents offline (one process, SQLite). Running them as a service needs: many workers that
claim tasks without stepping on each other, tasks that survive a worker crash, side effects (SMS, work orders, door
codes, control commands) that take effect exactly once, tasks that wait days for an approval without holding a
worker, and tenants that cannot read each other's rows. Design: the system design doc (21 sections). Decision by Lang
Ju (2026-11-29): one generic runtime (scenario plugins), Postgres, our own core plus a time-boxed Temporal spike run
against the same fault suite, so the build-or-buy call rests on measurements.

## Two backends, one workload

- **A, own runtime** (`src/horizon_bench/runtime/`): Postgres 16. `tasks` with `lease_owner`, `lease_expires_at`,
  `fencing_token`; claiming with `SELECT ... FOR UPDATE SKIP LOCKED`; heartbeat renews the lease; every write a
  worker makes carries its fencing token and is rejected if the token is stale; step log and events append-only,
  snapshots every N steps; side effects written to an `outbox` row in the same transaction as the step, with a
  unique idempotency key (task, step, call), and delivered by a sender process; approvals park the task
  (`waiting_approval`, no worker held) and a decision re-queues it; per-tenant row-level security on the business
  tables; a FastAPI surface (create with Idempotency-Key, get, approve with version, cancel).
- **B, Temporal spike** (branch `t14-temporal`): one workflow per task, the model call and each tool call as
  activities with retry policies, approvals as signals, side effects through activities that pass the same
  idempotency key to the sink. Temporal dev server.

**Workload**: rental tickets, one task per ticket, three tenants, the scripted `careful` policy behind a fake model
step whose latency follows the measured Flash distribution (median about 1.1 s, scaled down 10x for test time) and
which can be told to return 429 or time out. Side effects go to a sink that records every delivery with its
idempotency key, so duplicates are counted, not guessed. A reactor adapter (deadline per step with a code default
action when the model is late) is part of A only.

## Faults (each injected repeatedly on a run of at least 100 tasks)

| id | fault | what must hold |
|---|---|---|
| F1 | `kill -9` a worker at a random point | no task lost; no duplicate side effect; another worker resumes within the lease timeout |
| F2 | a worker paused (SIGSTOP) past its lease, then resumed (zombie) | its writes are rejected (stale fencing token); no duplicate side effect |
| F3 | crash after a side effect is sent but before the step is saved | the retry does not send it again (idempotency key) |
| F4 | model returns 429 / times out for 30 s | tasks wait and continue; none fail; delay measured |
| F5 | database connection drop (restart or terminate backends) | workers reconnect; nothing lost or duplicated |
| F6 | approval arrives hours later (simulated clock) | no worker held while waiting; the task resumes and finishes |
| F7 | a query that forgets the tenant filter (A only) | RLS returns only the own tenant's rows |

## Measured

Tasks lost, duplicate side effects (from the sink), stale writes rejected, time to resume after F1/F2 (p50, p95),
throughput (tasks per second) and task latency overhead against a fault-free run, and for the comparison: lines of
code we wrote, processes to operate, what each backend gives for free (versioning of in-flight work, history,
timers) and what it costs (determinism rules, extra service). Pass for both: zero lost, zero duplicates in every
fault; resume under 60 s with a 30 s lease.

No model API spend: everything runs against the fake model step.

## Amendment before any fault run (2026-11-29): a third backend, and stages

- **C, LangGraph spike** (branch `t14-langgraph`): the same rental loop as a LangGraph graph with the Postgres
  checkpointer and `interrupt` for approvals. LangGraph persists graph state but does not schedule work across
  workers, so claiming and leases come from A's `tasks` table; the comparison shows what the checkpointer gives and
  what it leaves to us. Same faults where they apply (F1, F3, F4, F6), same metrics.
- **Stages** (Gall's law, Lang Ju): A is built and tested in stages: v1 = schema, claim with SKIP LOCKED, lease +
  fencing, one transaction per step with outbox, sender with idempotency keys, F1-F3; v2 = approvals parking (F6),
  429 backoff (F4), DB drop (F5), RLS (F7); v3 = API and the reactor deadline adapter. Results are labelled by stage.
