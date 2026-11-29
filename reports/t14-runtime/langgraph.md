# T14 backend C: LangGraph spike, fault suite

Contract: [PLAN.md](PLAN.md) and its LangGraph amendment. The fault ids are the same as backend A ([own.md](own.md),
branch t14-runtime) and backend B ([temporal.md](temporal.md), branch t14-temporal). F7 (row-level security) belongs
to A only. Results are in `reports/t14-runtime/langgraph-runs/*.json`, one file per scenario, written by
`scripts/t14_langgraph_faults.py`.

**Setup.**
- The rental agent loop is a LangGraph `StateGraph`: model → (approval) → tool → model … → END. It is compiled with
  `PostgresSaver`, using langgraph 1.2.24, langgraph-checkpoint-postgres 3.2.1 and psycopg 3.3.9.
- Durability is `"sync"`, so a checkpoint is written at every super-step before the next one starts.
- Approvals use `interrupt()` / `Command(resume=...)`.
- Claiming across processes, leases (3 s, heartbeat 1 s), fencing tokens and the sink's key check are ours, in
  `runtime_langgraph/queue.py`. LangGraph has none of them.
- Each scenario runs 100 rental shifts (three tenants) on 8 worker processes, with Postgres 16 on the same host.
- The host is the cloud workspace: 2 vCPU, 7 GB. Each shift sends about 3.8 side effects, 382 in all, and the fake
  model step is scaled 10× down.
- F1, F1-exit, F2, F2-nofence, F3, F4, F6 and the durability baselines ran first (20:52–20:59). Baseline (re-run as
  the reference), F3n, F5 and the time-travel probe ran on a dedicated Postgres instance (21:55–21:57), so that F5's
  restart could not disturb anything else. Same host, same settings.

**Pass rule** (from the plan): no task lost, no side effect applied twice, and resume under 60 s.

## Results

| fault | what was done | done / 100 | lost | logical keys sent > once | deliveries / expected | applied twice | injections | resume p50 / p95 s | shift time p50 / p95 s | run s | pass |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F0 | no fault | 100 | 0 | 0 | 382 / 382 | 0 | – | – | 2.32 / 3.32 | 32.4 | yes |
| F1 | `kill -9` a busy worker every 1–3 s, replaced at once | 100 | 0 | 0 | 382 / 382 | 0 | 12 kills | 2.88 / 3.09 | 2.37 / 5.38 | 35.9 | yes |
| F2 | SIGSTOP a busy worker for 5 s (past the 3 s lease), our fence check before each send | 100 | 0 | 6 | 388 / 382 | 0 | 23 pauses | 2.88 / 3.38 | 2.36 / 5.78 | 62.9 | yes |
| F2 without our fence check | the same, sends not checked against the token | 100 | 0 | 33 | 415 / 382 | 0 | 17 pauses | 2.81 / 3.16 | 2.34 / 5.37 | 46.0 | only because the receiver dedupes |
| F3 | the worker `os._exit`s right after a send, before the step's checkpoint (8% of sends) | 100 | 0 | 31 | 413 / 382 | 0 | 31 crashes | 2.60 / 3.11 | 2.49 / 6.38 | 40.3 | yes |
| F3n | control: F3 with a fresh key on every delivery, so the receiver cannot tell a resend | 100 | 0 | 31 | 413 / 382 | **31** | 31 crashes | 2.62 / 2.98 | 2.67 / 5.84 | 41.0 | **no** (negative control) |
| F4 | three 3 s storms of 429s and model timeouts | 100 | 0 | 0 | 382 / 382 | 0 | 45 × 429, 24 timeouts, requeued | – | 2.31 / 6.74 | 41.1 | yes |
| F5 | Postgres stopped (`-m immediate`) at 8.2 s, started again 5.5 s later | 100 | 0 | 0 | 382 / 382 | 0 | 8 workers lost their connection and were replaced | first shift done 3.1 s after Postgres came back | 2.33 / 11.20 | 41.2 | yes |
| F6 | approvals answered 8 s late; all 8 workers killed at 6 s while 13 shifts waited | 100 | 0 | 0 | 382 / 382 | 0 | 8 kills, 33 approvals | – | 2.44 / 10.79 | 41.7 | yes |

Notes on the numbers:
- **Applied twice** is what the receiver did. It applies each key once. With the step's key (every row but F3n),
  a resend reaches it but changes nothing. In F3n each resend arrives under a new key, so all 31 were applied a
  second time. This is the same lesson as A's control (6 logical duplicates without a key) and B's control (30 extra
  deliveries when retrying blindly): none of the three runtimes makes a side effect happen once by itself.
- **Why resends happen.** LangGraph resumes a thread from its last checkpoint and re-runs the node that was in
  flight from its first line. A send inside that node runs again: in F3, 31 crashes gave 31 resends.
- **F2, zombies.** LangGraph's checkpointer is not fenced. A paused worker that wakes after losing its lease still
  writes checkpoints. We counted 17 "thread forks" (two checkpoints with the same parent) in F2, and 15 without the
  fence check. Our check before each send stopped every send made after the lease was lost: 33 such sends without
  it, 0 with it. Our fenced status writes refused 5 stale finishes and 3 stale parks. The 6 resends left in F2 were
  steps re-run after a takeover, and all were deduped. No shift was lost or finished without a report.
- **Resume** is from the fault to the next claim of that task by any worker. It sits at about 3 s in every fault
  because it is the lease length, a setting, not the design. A and B show the same.
- **F5.** Workers whose connection broke died and were replaced, with 1 s between respawn attempts while the server
  was down. Shifts resumed from their last checkpoint. The stall shows in the p95 shift time (11.2 s against 3.3 s):
  the 5.5 s outage plus the leases running out.
- **F6.** An interrupted shift is parked with no lease (`leased_while_waiting` = 0), so killing every worker while 13
  shifts waited cost nothing. The answer resumed each one from its checkpoint.

**Durability against cost.** All fault-free:
- per-step `"sync"`: 31.9–32.4 s;
- `"async"`: 30.6 s;
- `"exit"`, one checkpoint at the end: 30.9 s.

So the per-step checkpoint costs about 4–6% of run time here. With `"exit"` and kills (F1-exit), a killed shift
restarts from the beginning: 16 resends (15 keys), against 0 under `"sync"` with the same kills.

**Storage.** LangGraph writes 36 checkpoints per shift, about 255 KB per shift in `checkpoints`, `checkpoint_blobs`
and `checkpoint_writes`. Each checkpoint stores the full graph state, and old ones are kept. For comparison, B's
Temporal history is 31.6 KB median per ticket, and A's snapshot is about 38 KB. LangGraph is the heaviest of the
three. Production use would need pruning, or a lighter state with large parts kept out of it.

## Time travel and forks (`scripts/t14_langgraph_faults.py timetravel`)

This used one finished shift with an approval: 35 checkpoints, final step 16, report present.
- **Replay** from the checkpoint at step 7 (`invoke(None, config_at_step_7)`) reached the same final world. It
  re-ran every node after the checkpoint, so it re-sent one side effect (`tt002:12:reply`), and the receiver deduped
  it. A replay is a re-execution, not a view.
- **Fork** at the approval with the other answer (`update_state(..., {"decision": "reject"}, as_node="approval")`,
  then `invoke(None, ...)`): the work order came back "REJECTED by a human approver" instead of approved, and the
  world and report differ from the original.
- `Command(resume="reject")` sent to the old approval checkpoint changed nothing. The earlier "approve" is a saved
  pending write there, and LangGraph skips the node. Changing a past decision has to be done with `update_state` as
  that node.
- History grew from 35 to 97 checkpoints. Forks and replays add to the same thread and are never overwritten.

This is the same counterfactual the decisive-step analysis does with `hb branch`, here provided by the framework
for its own state. It does not reach outside effects: a fork that changes a past decision does not take back what
the original branch already sent.

## What LangGraph gives, what we wrote, what it costs

- **Gives:** a per-super-step checkpoint and resume from it, node retry policies, `interrupt` for approvals with no
  worker held while waiting, and time travel / forks of a thread.
- **We wrote** (`runtime_langgraph/queue.py`, 118 non-blank lines): claiming work across processes, leases with
  heartbeat, fencing tokens on our status writes, the fence check before sends, and the receiver's key check.
  Without these, F1/F2/F3 would lose or double work. LangGraph is a library inside one process, not a work
  distributor.
- **Code** (plain non-blank lines, the way own.md counts):
  - LangGraph-specific: graph 108 + worker 115 + package 7 = 230;
  - our queue / lease / fencing: 118;
  - runtime part together: 348, against A's 1038 and B's 176;
  - shared harness: workload 73 and fault driver 367;
  - tests: 112.
- **Costs:**
  - the heaviest storage of the three;
  - checkpoints are not fenced, so a zombie keeps writing to the thread;
  - re-running a node re-sends its effects;
  - the work queue and its operation are still ours.

## Against A and B (pass/fail only)

Throughput and latency are not comparable across the three yet. A runs a short shift per task (100 tasks,
4 workers), B one ticket per workflow (300 tickets at 15/s, 3 workers on a Mac), and C a full shift per thread
(100 tasks, 8 workers on 2 vCPU). The units of work differ.

| | A own Postgres runtime | B Temporal | C LangGraph |
|---|---|---|---|
| F1 kill -9 | pass | pass | pass |
| F2 zombie | pass; fencing refused 3 stale writes, the outbox sender is the only process talking to the receiver | pass; the server rejected 9 late completions, but a paused send can still reach the receiver | pass with our fence check; checkpointer not fenced (17 forks) |
| F3 crash after send | pass (outbox + key) | pass (ask the receiver first) | pass (receiver key) |
| F3 control without a key | 6 logical duplicates | 30 extra deliveries | 31 logical duplicates |
| F4 rate limits | v2, pending | pass | pass |
| F5 store down | v2, pending | pass (server kill) | pass (Postgres stop) |
| F6 approval wait + worker loss | v2, pending | pass | pass |
| resume | ≈ lease (3.3 s) | ≈ timeouts (3.1 s) | ≈ lease (2.9 s) |
| runtime code we wrote | 1038 | 176 | 348 |

**Limits:**
- one run per scenario;
- 2 vCPU for 8 workers, so CPU contention inflates shift times;
- the first group and the second group ran on two Postgres instances on the same host;
- a fake model;
- one approval path per shift.
