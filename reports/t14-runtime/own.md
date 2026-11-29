# T14 backend A: own runtime on Postgres, fault suite

Written by scripts/t14_faults.py. 4 workers, one outbox sender, lease 3.0 s, times scaled 10x down (fake model latency median about 0.11 s). Every fault reruns the same 100 tasks as the fault-free run (same seeds), so its effect count must equal F0's. Pass = no task lost, none failed, no logical duplicate side effect, every resume within twice the lease (6 s; 60 s with a 30 s lease) where one is measured, and every check holds. Stage v1 = claim, lease, fencing, one transaction per step, outbox and sender; v2 = approvals, model outage backoff, database drop, row-level security; v3 = the reactor deadline adapter.

| fault | stage | tasks | done | lost | failed | injections | effects | duplicate deliveries (same key) | logical duplicates | stale writes refused | resume p50 s | resume p95 s | resume max s | throughput tasks/s | mean task latency s | pass |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F0 no fault | v1 | 100 | 100 | 0 | 0 | 0 | 344 | 0 | 0 | 0 |  |  |  | 2.1 | 25.19 | True |
| F1 kill -9 a worker | v1 | 100 | 100 | 0 | 0 | 8 | 344 | 0 | 0 | 0 | 3.35 | 3.78 | 3.78 | 2.01 | 26.71 | True |
| F2 zombie (SIGSTOP past the lease) | v1 | 100 | 100 | 0 | 0 | 8 | 344 | 0 | 0 | 7 | 3.43 | 4.51 | 4.51 | 1.62 | 33.19 | True |
| F3 crash after send (outbox + key) | v1 | 100 | 100 | 0 | 0 | 3 | 344 | 3 | 0 | 0 |  |  |  | 2.02 | 24.9 | True |
| F3 control: direct send, no key | v1 | 100 | 100 | 0 | 0 | 6 | 350 | 0 | 6 | 0 |  |  |  | 1.95 | 27.16 | False |
| F4 model 429, then timeouts | v2 | 100 | 100 | 0 | 0 | 292 | 344 | 0 | 0 | 0 |  |  |  | 1.89 | 30.24 | True |
| F5 database connections dropped | v2 | 100 | 100 | 0 | 0 | 4 | 344 | 0 | 0 | 0 | 3.56 | 4.76 | 4.76 | 2.07 | 25.59 | True |
| F6 approval arrives late | v2 | 100 | 100 | 0 | 0 | 1 | 344 | 0 | 0 | 0 |  |  |  | 1.93 | 29.11 | True |
| F7 query without a tenant filter | v2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |  |  |  |  | 0.0 | True |
| R1 reactor: model late, deadline | v3 | 30 | 30 | 0 | 0 | 16 | 229 | 0 | 0 | 0 |  |  |  | 0.9 | 19.68 | True |

Checks and notes per fault:

| fault | checks | note |
|---|---|---|
| F0 no fault |  |  |
| F1 kill -9 a worker | same effects as the fault-free run: yes |  |
| F2 zombie (SIGSTOP past the lease) | same effects as the fault-free run: yes |  |
| F3 crash after send (outbox + key) | same effects as the fault-free run: yes |  |
| F3 control: direct send, no key |  | negative control: meant to fail |
| F4 model 429, then timeouts | same effects as the fault-free run: yes | 284 calls got 429 and 8 timed out over two 3 s windows; up to 66 tasks waited in waiting_retry; first step saved [0.09, 0.08] s after each window; wall time 52.9 s against 47.7 s without the fault (+5.2 s for 6 s of outage) |
| F5 database connections dropped | same effects as the fault-free run: yes, workers survived the drops: yes |  |
| F6 approval arrives late | same effects as the fault-free run: yes, tasks parked: yes, every worker free while tasks waited: yes, parked tasks finished on a new fleet: yes | 1 approval rounds, up to 29 tasks parked at once with no worker held; the fleet was killed and replaced 1 times while they waited |
| F7 query without a tenant filter | org_a sees only its own rows: yes, org_b sees only its own rows: yes, org_c sees only its own rows: yes, no tenant set: no rows: yes, cross-tenant update touches nothing: yes, cross-tenant insert refused: yes, the superuser still sees all, so the app must never connect as one: yes | 10 rooms and 10 bills per tenant, 3 tenants; SELECT * FROM rooms as hb_app returns 10 for org_a, 0 with no tenant set, 30 as the superuser |
| R1 reactor: model late, deadline | steps degraded, not stalled: yes, no task waited for the model: yes, every step within the deadline (+0.5 s): yes, plant check no_trip as without the fault: yes, plant check time_in_band as without the fault: yes | 16 of 900 steps degraded; checks that need the model fail in the window as expected (alarms acknowledged in time: 26 -> 25 of 30 tasks) |

Code we wrote for this backend: 1436 non-blank lines (src/horizon_bench/runtime/, schema included). Processes to operate: Postgres, workers, one sender.
---

Everything below this line is written by hand. Rerunning the script rewrites only the tables above.

## Where these numbers come from

- **Run.** One full run of every fault with the code in this commit:
  `scripts/t14_faults.py --faults F0,F1,F2,F3,F3c,F4,F5,F6,F7,R1 --tasks 100`.
- **Machine.** The Linux workspace (2 CPUs, 7 GB), Postgres 16 on the same machine. The Temporal spike ran on a
  MacBook Air, so absolute timings are not comparable between the two.
- **Earlier run.** A run of the same code before this commit gave the same pass/fail on every fault. It also gave
  the same effect counts, and resume times within 0.7 s of these.

## The F2 outlier from v1 (resume p95 30.18 s), explained and fixed

- **Old claim order.** In v1 the claim ordered candidates by `priority DESC, next_run_at`. All 100 tasks are created
  in one batch, so their `next_run_at` values tie. A task whose holder had been paused past its lease therefore had
  no precedence over the queue: one waited about 30 s, until most of the queue was drained, before a worker took
  it.
- **New claim order.** v2 orders the claim:
  - abandoned tasks first (`running` with an expired lease);
  - then tasks already started (back from an approval or a retry) by start time;
  - then new tasks.

  Work in progress finishes before new work begins.
- **Result.** F2 resume p95 went from 30.18 s to 3.85 s, then 4.51 s in this run; the max equals the p95. Every
  resume is now within twice the 3 s lease.
- **Evidence and inference.** The fix and the drop are measured. That ties in `next_run_at` caused the wait is
  inferred from the claim query, not traced step by step.

## v2 in one line each

- **F4, model 429 then timeouts.** The fault is two 3 s outage windows (scaled from 30 s). 284 calls got 429 and 8
  timed out; up to 66 tasks waited in `waiting_retry` with exponential backoff and full jitter. The first step after
  each window was saved 0.08–0.09 s after the window ended. Wall time rose 5.2 s for 6 s of outage. No task was
  lost and no effect was duplicated.
- **F5, database connections dropped.** 4 drops. Workers and the sender reconnect (the fix in v2: `InterfaceError`
  is treated as a lost connection, like `OperationalError`). Resume p95 was 4.76 s, and the effects equal F0's.
- **F6, approval arrives late.** Up to 29 tasks were parked in `waiting_approval` with no worker held. The whole
  fleet was killed and replaced while they waited, and the parked tasks finished on the new fleet. A decision that
  lands while a worker is still parking the task is not lost, because the claim also picks up decided approvals.
- **F7, row-level security.** As the application role `hb_app`, `SELECT * FROM rooms` returns tenant A's 10 rows
  for A, and 0 rows when no tenant is set. Cross-tenant updates touch nothing and cross-tenant inserts are refused.
  The superuser still sees all 30 rows, so the application must never connect as one.
- **R1 (v3), reactor deadline.** The model was made late on purpose. 16 of 900 steps were degraded to the safe
  default inside the deadline, and none waited for the model. The plant checks `no_trip` and `time_in_band` are the
  same as without the fault. Only checks that need the model fell inside the window (alarms acknowledged in time,
  26 to 25 of 30).

## Inputs for the three-way comparison (A own, B Temporal, C LangGraph)

The same metrics as `temporal.md`, for A. Overhead is against A's own fault-free run (F0: 47.7 s, mean task latency
25.2 s).

| fault | lost | logical duplicates (applied twice) | duplicate deliveries of one key | resume p50 / p95 s | run time vs F0 | mean task latency vs F0 | pass |
|---|---|---|---|---|---|---|---|
| F1 kill -9 ×8 | 0 | 0 | 0 | 3.35 / 3.78 | +4% | +1.5 s | yes |
| F2 SIGSTOP past the lease ×8 | 0 | 0 | 0 (7 stale writes refused by fencing) | 3.43 / 4.51 | +30% | +8.0 s | yes |
| F3 crash right after a send ×3 | 0 | 0 | 3 (deduped by key at the sink) | – | +4% | −0.3 s | yes |
| F3 control: direct send, no key | 0 | **6** | – | – | +8% | +2.0 s | **no** (meant to fail) |
| F4 model 429 + timeouts, 2 × 3 s | 0 | 0 | 0 | – | +11% | +5.1 s | yes |
| F5 database connections dropped ×4 | 0 | 0 | 0 | 3.56 / 4.76 | +1% | +0.4 s | yes |
| F6 approval late, fleet replaced | 0 | 0 | 0 | – | +9% | +3.9 s | yes |
| F7 row-level security | – | – | – | – | – | – | yes (A only) |

**Read with care. The two spikes do not define a task or an effect the same way.**
- **Task size.** A's task is a short rental shift: horizon 16, 3–4 tickets, about 3.4 effects. B's task is one
  ticket.
- **Load.** A runs 100 tasks on 4 workers. B runs 300 tickets on 3 workers × 8 slots, at 15 per second.
- **Fault size.** The fault parameters differ, for example a 3 s outage window against B's 30 s storm.
- **What compares.** Pass/fail on every fault, and the controls: A's no-key send makes 6 logical duplicates, B's
  blind resend 30 duplicate deliveries.
- **What does not.** Throughput and latency. A fair timing comparison needs the same tickets at the same rate on
  the same machine.

**What each design costs:**

| | A own runtime | B Temporal |
|---|---|---|
| code we wrote | 1436 non-blank lines (`src/horizon_bench/runtime/`, schema included) | about 176 (B's count, same rule) |
| processes to run | Postgres, workers, one outbox sender | Temporal (4 services plus its database in production, or Temporal Cloud), workers, the sink's own dedupe |
| exactly-once effects | outbox + idempotency key, written by us | activity retries + an idempotency key, still written by us |
| tenant isolation | Postgres row-level security (F7) | not provided; to be built in the activities |
| model-late deadline (reactor) | deadline adapter, degrades a step (R1) | to be built |
