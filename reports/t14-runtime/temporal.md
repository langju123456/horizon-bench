# T14 backend B: Temporal spike, fault suite

Contract: [PLAN.md](PLAN.md). Same rental workload and fault ids as backend A ([own.md](own.md)); F7 (row-level
security) is A only. Results: `reports/t14-runtime/temporal/*.json`, one file per scenario, written by
`horizon_bench.runtime_temporal.driver`.

**Setup.**
- Temporal CLI 1.10.1 dev server (Server 1.32.2, SQLite file) on a MacBook Air, with temporalio (Python SDK).
- 3 workers × 8 activity slots and one sink process.
- 300 rental tickets per scenario, three tenants, started at 15 tickets/s.
- The scripted `careful` policy runs behind a fake model step. Its latency is lognormal with a median of 0.11 s
  (the measured Flash median of 1.1 s scaled down 10×), so a ticket's own model time is p50 0.41 s and p95 0.64 s.
- p50 is 6 activities per ticket, max 9, and 306 side effects across the 300 tickets.

**Pass rule** (from the plan): zero tasks lost and zero duplicate side effects in every fault, and resume under 60 s.

## Results

| fault | what was done | done / 300 | lost | duplicate deliveries (keys sent > once) | deliveries / expected | activity retries | resume p50 / p95 s | ticket latency p50 / p95 s | throughput tickets/s | run s | pass |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F0 | no fault | 300 | 0 | 0 | 306 / 306 | 0 | – | 1.00 / 1.53 | 14.34 | 20.9 | yes |
| F1 | `kill -9` the busiest worker at 5, 10 and 15 s, replaced 1 s later | 300 | 0 | 0 | 306 / 306 | 18 | 3.07 / 3.17 (7 steps cut off, 7 resumed elsewhere) | 1.05 / 10.85 | 10.46 | 28.7 | yes |
| F2 | SIGSTOP the busiest worker for 4 s (twice the 2 s activity timeout), three times | 300 | 0 | 0 | 306 / 306 | 44 | 3.13 / 3.16 (9 cut off, 9 resumed) | 1.08 / 4.67 | 14.31 | 21.0 | yes |
| F3 | the worker exits (`os._exit`) right after a send, before Temporal hears back; a supervisor restarts it | 300 | 0 | 0 | 306 / 306 | 180 | 0.06 / 3.09 (60 steps) | 10.76 / 23.87 | 7.05 | 42.6 | yes |
| F3n | control: F3 with the retry sending blindly (no check with the receiver first) | 300 | 0 | **30** | **336** / 306 | 212 | 0.06 / 0.14 | 1.54 / 23.92 | 6.63 | 45.2 | **no** (negative control) |
| F4 | the model returns 429 for 30 s from t = 10 s | 300 | 0 | 0 | 306 / 306 | 324 | – | 23.90 / 32.23 | 6.70 | 44.8 | yes |
| F5 | `kill -9` the Temporal server at t = 10 s, restart it 5 s later on the same database file | 300 | 0 | 0 | 306 / 306 | 12 | see note | 1.61 / 6.74 | 14.01 | 21.4 | yes |
| F6 | approvals answered 20 s late; every worker killed and replaced while tickets wait | 300 | 0 | 0 | 306 / 306 | 12 | approval → done 0.18 / 10.22 (22 tickets waited) | 1.12 / 21.03 | 7.49 | 40.1 | yes |

Notes on the numbers:
- **Duplicate deliveries.** Counted at the sink, from what arrived: a key that reached it more than once counts. The
  sink applies each key once (INSERT OR IGNORE), so applied-twice is 0 everywhere, F3n included. F3n shows how many
  times a receiver without its own dedupe would have acted twice.
- **Missing effects.** The set of effects that reached the sink equals the expected set exactly in every scenario:
  missing and unexpected are both 0.
- **Resume.** For each step in flight on the faulted worker at the moment of the fault, this is the time until that
  step finished on another worker.
- **F5 resume.** The resume figure (0.09 / 0.13 s) is measured on the worker side. Activities in flight kept running
  on the workers while the server was down, and only their completions waited, so that number understates the
  stall. The stall shows in latency p95: 6.74 s against 1.53 s, which is the 5 s outage plus reconnects.
- **Throughput.** At 15 tickets/s offered, throughput is bound by the arrival rate, so overhead shows in run time and
  latency rather than in tickets/s. For capacity, see the next section.

**Overhead against fault-free** (F0: 20.9 s run, latency p95 1.53 s):

| fault | run time | latency p95 | read |
|---|---|---|---|
| F1 | +37% | +9.3 s | three kills; activities resume in about 3 s, but the p95 of 10.85 s matches the Python SDK's default `sticky_queue_schedule_to_start_timeout` of 10 s (the next workflow task of a ticket cached on the dead worker waits that long before it moves to the shared queue); inferred, not measured separately |
| F2 | +0.5% | +3.1 s | a pause costs about one timeout |
| F3 | +104% | +22.3 s | 26 crashes, each taking 8 in-flight activities down with it |
| F4 | +114% | +30.7 s | the storm is 30 s long; nearly all of the delay is the storm itself, plus about 10 s to drain the backlog |
| F5 | +2% | +5.2 s | — |
| F6 | +92% | +19.5 s | the 20 s approval delay; tickets that needed no approval kept a p50 of 1.12 s |

F3 and F3n had the same number of crashes but p50s of 10.8 s and 1.5 s. Under repeated crashes the median depends on
when the crashes land relative to arrivals. With one run each, read the p95 (23.9 s in both) and the run time
(42.6 s and 45.2 s), not the p50.

## Capacity and history size

**Fault-free runs at higher offered load** (300 tickets; `temporal/capacity-rate30`, `capacity-rate60`):

| offered tickets/s | achieved tickets/s | latency p50 / p95 s |
|---|---|---|
| 15 | 14.3 | 1.00 / 1.53 |
| 30 | 26.6 | 1.17 / 1.74 |
| 60 | 31.0 | 2.56 / 4.82 |

- **Throughput ceiling.** About 31 tickets/s, or roughly 190 activities/s, on 3 workers × 8 slots against the dev
  server on a laptop. Whether the slots or the dev server's SQLite is the limit was not separated.
- **Per-ticket overhead.** A ticket's own model time is p50 0.41 s and its latency is p50 1.0 s. That puts Temporal's
  scheduling, plus the two local progress posts per activity, at roughly 0.1 s per activity on this setup.
- **Overhead at unscaled latency.** At the real model latency (1.1 s median per call), the same 0.1 s is under 10%
  of a step.

**History per ticket** (30 sampled tickets in F0): p50 45 events and 31.6 KB as JSON; max 59 events and 44.9 KB.
- Temporal's limits are 51,200 events / 50 MB of history per workflow and 2 MB per payload, with warnings at
  10,240 events / 10 MB and 512 KB.
- A 60-step ticket is far from these limits. History grows because the workflow passes everything the ticket has
  read (`data`) into every `model_step`, so each step's input is stored again.
- A long-horizon agent that passes its whole context on every step will meet the 2 MB payload limit first. The
  remedies are to pass references and keep blobs outside Temporal, or to use continue-as-new. This spike does
  neither.

## What failed, and what is not proven

- **Nothing in F1–F6.** No ticket was lost, failed or delivered an effect twice.
- **F3n is the failure the suite was built to show.** Temporal on its own runs activities at least once. An activity
  that crashes after its side effect is retried and sends again: 26 crashes produced 30 extra deliveries.
  - The ask-the-receiver-first check (GET /delivered for the idempotency key before POST /deliver) brought this to 0.
  - The receiver's own dedupe by key would have kept the effect single even without it.
  - Temporal's docs say the same: an activity may run more than once even when the workflow sees it complete once,
    so the called service should dedupe by a key.
- **A zombie can still send, and Temporal does not stop it.** In F2 the server rejected the 9 late completions from
  the paused worker, so workflow state stayed single. Temporal fences its own history; it does not fence the
  outside world.
  - A paused `send_effect` that already passed its check could deliver after its retry had delivered.
  - In this run none did (306 deliveries), but nothing in Temporal prevents it. Only the key at the receiver does.
  - Backend A sends from an outbox through a separate sender process, so a zombie worker there cannot reach the
    receiver directly. That is a structural difference, not a tuning one.
- **F6 used a 20 s wall-clock delay, not hours on a simulated clock.** It shows that a waiting ticket holds no worker:
  every worker was killed during the wait and fresh ones finished all 22 tickets. It does not show behaviour over
  days, such as retention, or a deploy landing during the wait.
- **No deploy was made mid-run.**
  - The workflow returns `HARNESS_VERSION = "rental-careful-v1"`, and the workflow module is deterministic: it
    imports only temporalio and decides only from activity results and signals.
  - A change to the loop while tickets are in flight would need `workflow.patched("…")` around the new branch, then
    `deprecate_patch`, then removal; or Worker Versioning, which pins each workflow to the build it started on.
  - Not exercised here.
- **One run per scenario, on one laptop.** p95s from 7 to 60 interrupted steps are rough.

## Cost to build and run

- **Code we wrote** (non-blank, non-comment, non-docstring lines):
  - Temporal-specific: 154 lines (activities 77, workflow 53, worker 24); 176 counted as plain non-blank lines, the
    way own.md counts.
  - Shared harness both backends could use: 516 lines (workload 69, sink 109, fault driver 338).
  - Tests: 89 lines.
  - Against backend A's 1038 non-blank lines for the runtime itself.
- **Processes to operate**:
  - In this spike: one `temporal server start-dev` binary with a SQLite file, the workers, and the sink (the sink
    stands in for the outside world).
  - In production, the Temporal Service is a Frontend service plus History, Matching and internal Worker services and
    a database (Cassandra, MySQL or PostgreSQL), with Elasticsearch optional for advanced visibility. That is a
    second stateful system beside the business Postgres, or Temporal Cloud as a paid dependency.
  - Backend A runs Postgres, its workers and one sender.

**What Temporal gave for free**:
- the event history and replay (a ticket resumes from its last recorded activity after any crash);
- retries with backoff, including honouring the 429's `next_retry_delay`;
- start-to-close timeouts that detect dead and paused workers;
- server-side rejection of stale activity completions;
- durable signals and waits;
- a CLI and UI to inspect any ticket's history (`temporal workflow show`);
- a versioning API for in-flight code.

Backend A has to build each of these: lease and fencing token, the outbox, backoff, approval parking.

**What it cost**:
- **Determinism rules.** The model's answer must be an activity, there is no clock or randomness in the workflow, and
  the workflow module cannot import the harness.
- **History growth.** It grows with what is passed per step (above).
- **Per-activity scheduling overhead.**
- **Defaults that set the tail after a crash.** The 10 s sticky-queue timeout is the likely cause of F1's p95, and
  it has to be tuned; the per-activity timeouts are likewise tunables.
- **A second stateful service** to run or buy.
- **Unseen side effects.** The idempotency key and ask-first check are still ours to write, because Temporal does not
  see side effects.
- **Learning curve.** Workflow vs activity, sticky queues, patching, and replay failures as a new class of
  production error.

## Honest comparison with backend A (A at af9f048, stage v1, F0–F3 only)

- **Pass/fail can be compared; throughput and latency cannot yet.**
  - A ran 100 tasks with 4 workers and recorded 344 effects (about 3.4 per task), with a mean task latency of 27 s.
  - B ran 300 tickets with 306 effects and a p50 latency of 1 s.
  - The two loops differ in what a task is, or in what an effect counts. Until both run the same tickets at the
    same arrival rate, compare the pass columns only.
- **Both pass F1–F3** with zero lost and zero logical duplicates. Both negative controls fail (A's direct send with no
  key gave 6 logical duplicates; B's blind resend gave 30 duplicate deliveries). In both designs, exactly-once effect
  comes from the receiver-side key, not from the runtime.
- **Resume after a kill** is about 3 s in both (A 3.28 / 3.57 s with a 3 s lease; B 3.07 / 3.17 s with a 2 s timeout).
  These are tunables, not properties.
- **Zombies.** A refuses the zombie's database writes by fencing token (3 refused), and its outbox keeps the zombie
  away from the receiver. B refuses the zombie's completions in the server, but the zombie's activity can still talk
  to the receiver.
- **Build or buy.** B is about one-sixth of the code for the runtime part (176 against 1038 non-blank lines, counted
  the same way). It moves the cost to operating Temporal
  and to its programming model. A keeps one database and full control: RLS on the same rows (F7), tenant-aware
  claiming, and the reactor deadline adapter, which B does not have.

## How to run

```bash
brew install temporal                          # the CLI, which carries the dev server
pip install -e '.[temporal]'                   # temporalio
PATH=/opt/homebrew/bin:$PATH bash scripts/t14_temporal_faults.sh       # F0 F1 F2 F3 F3n F4 F5 F6, 300 tickets each
SCENARIOS="F2" TASKS=100 bash scripts/t14_temporal_faults.sh           # one scenario, fewer tickets
.venv/bin/python -m horizon_bench.runtime_temporal.driver --scenario F0 --rate 60 \
    --out reports/t14-runtime/temporal/capacity-rate60                 # capacity
pytest tests/test_runtime_temporal.py          # unit tests always; the live ticket test needs a dev server on 7233
```

Each scenario starts its own dev server, sink and workers in a temporary directory and stops them at the end.

## Temporal docs opened for this report

- [Retry policies](https://docs.temporal.io/encyclopedia/retry-policies): activities retry by default (1 s initial
  interval, coefficient 2, max 100× initial, unlimited attempts), workflows do not, and a failure's next retry delay
  overrides the interval.
- [Activity definition](https://docs.temporal.io/activity-definition): activities may run more than once, should be
  idempotent, and an idempotency key lets the called service drop duplicates.
- [Workflow execution limits](https://docs.temporal.io/workflow-execution/limits): 51,200 events / 50 MB per history;
  warning at 10,240 events / 10 MB.
- [Self-hosted defaults](https://docs.temporal.io/self-hosted-guide/defaults): payload error at 2 MB (warning at
  512 KB); history limits configurable.
- [Versioning, Python SDK](https://docs.temporal.io/develop/python/workflows/versioning): `workflow.patched`,
  `deprecate_patch`, and Worker Versioning.
- [Message passing, Python SDK](https://docs.temporal.io/develop/python/workflows/message-passing): signals and
  `workflow.wait_condition`.
- [Temporal architecture](https://docs.temporal.io/encyclopedia/architecture/temporal-architecture): Frontend,
  History, Matching and Worker services, plus a required database.
