# T14: three durable runtimes for the rental agent, compared

Three backends ran the same fault ids against the same rental agent loop:
- **A, own runtime.** Postgres claiming, leases and fencing, an outbox with one sender, and row-level security. See [own.md](own.md), at commit e8daf20, stages v1 to v3.
- **B, Temporal.** A workflow per ticket on the Temporal CLI dev server. See [temporal.md](temporal.md), at 04110a2.
- **C, LangGraph.** A `StateGraph` with `PostgresSaver`, plus our own claim, lease and fence layer. See [langgraph.md](langgraph.md), at 71ea568.

The plan, written before any run, is [PLAN.md](PLAN.md). Raw results are in `own.json`, `temporal/*.json` and `langgraph-runs/*.json`. Each scenario ran once. This page adds no new runs: every number below comes from those three reports.

## Read this first: what compares and what does not

**Comparable:**
- **Pass or fail on each fault.** The pass rule is the same for all three: no task lost, no side effect applied twice, and resume within the plan's bound.
- **The direction of each control.** Without an idempotency key, all three apply side effects twice.
- **Mechanisms.** Who refuses a zombie's write, and where an effect is deduped. These are properties of the design, not of the load.

**Not comparable** (the numbers are in the tables, but do not rank backends by them):
- **Unit of work.** A's task is a short shift: horizon 16, 3 to 4 tickets, about 3.4 effects. B's task is one ticket, with 306 effects across 300 tickets. C's task is a full shift, about 3.8 effects.
- **Load.** A ran 100 tasks on 4 workers. B ran 300 tickets on 3 workers × 8 slots, arriving at 15 per second. C ran 100 shifts on 8 workers.
- **Host.**
  - A and C ran in the Linux cloud workspace: 2 vCPU, Postgres 16 on the same host. C ran 8 workers on those 2 vCPU, so its times are inflated by CPU contention.
  - B ran on a MacBook Air, against the dev server's SQLite file.
- **Fault size.** The same fault id was injected differently. For example, F4 was two 3 s windows for A, one 30 s storm for B, and three 3 s storms for C. F5 dropped connections for A, killed the Temporal server for B, and stopped Postgres for C.
- **Counts.** Injection counts differ (A 8 kills, B 3, C 12), so retries, resends and duplicates in the controls scale with them, not with the backend.
- **Resume time.** It sits at about 3 s in all three because it equals the lease or timeout setting: 3 s for A and C, 2 s plus a retry for B. It is a tunable, not a property.
- **Storage.** The figures measure different things: A's latest snapshot, B's full history of one ticket, and C's full checkpoint history of one shift.

A fair timing comparison needs the same tickets, at the same arrival rate, on the same machine. That has not been run.

## Faults F0 to F7, the controls and R1

"Dup" means a logical duplicate: the same action applied twice. A resend of the same key that the receiver drops is counted separately, as a deduped resend.

| fault | A own runtime | B Temporal | C LangGraph |
|---|---|---|---|
| F0 no fault | pass: 100/100 tasks, 344 effects | pass: 300/300 tickets, 306/306 effects | pass: 100/100 shifts, 382/382 effects |
| F1 `kill -9` a worker | pass: 8 kills, 0 lost, 0 dup, resume p50/p95 3.35/3.78 s | pass: 3 kills, 0 lost, 0 dup, 18 activity retries, resume 3.07/3.17 s | pass: 12 kills, 0 lost, 0 dup, resume 2.88/3.09 s |
| F2 zombie (SIGSTOP past the lease) | pass: 8 pauses; fencing refused 7 stale writes; 0 dup; resume 3.43/4.51 s | pass: 3 pauses; the server rejected 9 late completions; 0 dup; resume 3.13/3.16 s | pass, **with our fence check**: 23 pauses; 5 stale finishes and 3 stale parks refused; 0 applied twice; resume 2.88/3.38 s |
| F3 crash right after a send | pass: 3 crashes, 3 same-key resends deduped, 0 dup | pass: 26 crashes, 0 duplicate deliveries (asks the receiver first) | pass: 31 crashes, 31 same-key resends deduped, 0 applied twice |
| **Control:** F3 without a usable key | **fails as designed**: 6 logical duplicates | **fails as designed**: 30 duplicate deliveries (336/306) | **fails as designed**: 31 applied twice |
| **Control:** F2 without a fence on sends | not run (in A only the sender talks to the receiver) | not run (Temporal has no such fence; see recovery notes) | 33 sends made after the lease was lost; passed only because the receiver deduped |
| F4 model 429 and timeouts | pass: 284 × 429 and 8 timeouts in 2 × 3 s windows; up to 66 tasks waited; +5.2 s wall time | pass: one 30 s storm; 324 retries; latency p95 32.2 s against 1.5 s | pass: 3 × 3 s storms; 45 × 429 and 24 timeouts, requeued; 0 lost |
| F5 store down | pass: 4 database connection drops; resume 3.56/4.76 s | pass: Temporal server killed for 5 s; latency p95 6.7 s | pass: Postgres stopped for 5.5 s; first shift done 3.1 s after it came back |
| F6 late approval, workers lost while waiting | pass: up to 29 parked with no worker held; fleet replaced; all finished | pass: 22 waited 20 s; every worker killed; approval to done 0.18/10.22 s | pass: 13 waited; all 8 workers killed; 0 leases held while waiting |
| F7 a query without the tenant filter | pass: row-level security; 0 cross-tenant rows read, updated or inserted. A superuser still sees everything. | **not provided**: would have to be built in the activities | **not provided**: would have to be built in the graph or the store |
| R1 model late, step deadline (reactor) | pass: 16 of 900 steps degraded inside the deadline; plant checks unchanged | **not built** | **not built** |

## Per backend: what it costs and what it lacks

All code counts use one rule:
- non-blank lines, comments and docstrings included;
- the runtime part only: what a deployment would ship, schema included;
- harness (workload generator, fake model and receiver, fault driver) and tests are counted separately.

These counts replace the per-report figures (A 1038 or 1436, B 176, C 348). Those used different rules or earlier stages.

| | A own runtime | B Temporal | C LangGraph |
|---|---|---|---|
| runtime code we wrote | **618**: claim, lease, fencing, step transaction, outbox sender, backoff, approval parking, RLS schema. **751** with the HTTP API (133), which B and C do not have. | **183**: workflow 62, activities 84, worker 30, package 7 | **348**: graph 108, worker 115, our queue/lease/fence 118, package 7 |
| harness and tests | 755 harness (fault suite 440, fake services 114, adapter 142, script 79); 122 test lines | 570 harness (driver 357, sink 118, workload 85, script 10); 91 test lines | 440 harness (workload 73, script 367); 109 test lines |
| agent loop | the existing `Runner`, unchanged; the runtime is a `Store` behind it | rewritten as a deterministic workflow | rewritten as graph nodes |
| storage per task (units differ) | latest snapshot only, upserted: about 38 KB of JSON per shift before zlib | full history: median 45 events / 31.6 KB per **ticket**, kept until retention | 36 checkpoints / about 255 KB per **shift**, all kept, no pruning |
| processes to operate | Postgres (the business database), workers, one sender | the Temporal Service (Frontend, History, Matching, Worker services plus its own database) or Temporal Cloud; workers; the receiver's dedupe | Postgres, workers; LangGraph is a library inside each worker |
| new stateful system | none | one, to run or to buy | none (new tables in the same Postgres) |

**Recovery notes:**
- **A.**
  - A dead worker's lease expires and another worker claims the task. Abandoned tasks are claimed first, then started ones, then new ones.
  - Fencing tokens make a zombie's step commit fail.
  - Effects leave only through the outbox sender, so a zombie worker never reaches the receiver.
  - The v1 F2 outlier (p95 30.18 s) came from ties in the claim order. Claiming abandoned tasks first fixed it.
- **B.**
  - A start-to-close timeout detects a dead or paused worker, and the activity retries elsewhere.
  - The server rejects stale completions, so workflow state stays single.
  - A paused activity that already passed its check can still deliver to the outside. Only the receiver's key stops it.
  - The F1 tail (latency p95 10.85 s) matches the Python SDK's 10 s sticky-queue timeout. That cause is inferred, not measured separately.
- **C.**
  - A thread resumes from its last checkpoint and re-runs the in-flight node from its first line, so a send inside that node runs again.
  - The checkpointer is not fenced. A zombie keeps writing: 17 thread forks in F2.
  - Work distribution (claim, lease, heartbeat) and the fence before each send are ours, not LangGraph's.
  - With checkpoints written only at exit (`durability="exit"`), a killed shift restarts from the beginning: 16 resends, against 0 with per-step checkpoints.

**What each lacks:**
- **A.**
  - No history viewer, replay tool or fork of a past task; the snapshot keeps only the latest state.
  - No API for versioning in-flight code; not exercised.
  - The most code of the three to own, test and keep correct.
  - Its throughput ceiling was not measured.
- **B.**
  - No tenant isolation and no tenant-aware claiming.
  - No step deadline adapter (R1).
  - No fence between a zombie activity and the outside world.
  - Exactly-once effects are still ours: the key and the ask-first check.
  - Determinism rules, and a 2 MB payload limit that a long-horizon agent passing its whole context would reach first.
  - A second stateful service to run.
- **C.**
  - No work distribution and no fencing.
  - A re-run node re-sends its effects.
  - The heaviest storage of the three, growing with every replay and fork.
  - No tenant isolation and no R1.
- **What B and C give that A does not:**
  - B: an inspectable event history with replay, a CLI and UI per ticket, durable signals, and a versioning API.
  - C: time travel and forks of a thread. A fork with the other approval answer changed the outcome, which is the counterfactual `hb branch` does. A replay is a re-execution: it re-sent one effect, which was deduped.

## What every backend still needs from us

- **An idempotency key that the receiver enforces.** All three controls apply effects twice without one. No runtime makes a side effect happen once on its own.
- **A fence between a worker that lost its lease and the outside world.** In A this is structural: only the outbox sender sends. In C it is a check before each send. In B nothing provides it.
- **A fault suite that runs on every runtime change.** All three passed F1 to F6 only after design choices that are easy to undo, such as claim order, durability mode or the fence check.

## Decision (draft): rental SaaS v1 and v2, by Gall's law

Gall's law: a complex system that works evolved from a simple system that worked. So choose the smallest backend that passes the faults the product needs today. Add a service only when a measured need forces it.

**v1 (first landlords; tickets close in minutes, approvals within hours; one region): A, our own runtime, on the business Postgres.**
- **The only one that passed all of F0 to F7 and R1.** That includes tenant isolation on the same rows (F7), which a multi-tenant rental product cannot skip.
- **No second stateful system.** It runs as one database, the workers and one sender.
- **The agent loop stays as it is.** The runtime is a `Store` behind the existing `Runner`.
- **Its cost is ownership:** about 620 lines of runtime, plus the fault suite as the gate on every change.

**Kept from the other two:**
- From B, ask the receiver first, and treat idempotency keys as part of each effect's contract.
- From C, per-step checkpoints and forks as an offline debugging tool, through `hb branch` on stored runs. LangGraph is not part of the serving path.

**v2: revisit Temporal when one of these is measured, not before:**
- waits of days with deploys landing during the wait, which needs versioning of in-flight code;
- many workflow types or teams, where building inspection and replay ourselves costs more than running or buying Temporal;
- throughput beyond one Postgres queue. A's ceiling has not been measured, so this comes first: the same tickets, at the same rate, on the same machine, across A and B.

**What would change this draft:**
- **Still untested, in every backend:** a deploy mid-task, and approval waits of days on a simulated clock. Every F6 ran for seconds.
- **One run per scenario.** p95s from a few dozen resumes are rough.
- **Not chosen for v1:** LangGraph plus our queue layer. It needs about half of A's code, but it still lacks F7, and it is the heaviest on storage.
