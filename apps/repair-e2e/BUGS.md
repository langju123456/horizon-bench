# Bugs the end-to-end runs caught

Each entry is tagged with the layer it sits in and what it would cost the business:

- **model decision**: what the model chose to do with the tools and results it had;
- **harness**: the agent service around the model (pauses, recovery, retries, tracing);
- **integration**: two services talking (callbacks, processes, ports, deliveries);
- **product rule**: a business rule missing, ambiguous, or encoded differently in two places.

Entries 1-4 failed only when the services ran as separate processes; the segment tests passed at the time. Entries
5-6 came from the second round (more request types, real-model scenario). Each has the commit of the fix.

| # | Layer | Business cost if shipped | Found by |
| --- | --- | --- | --- |
| 1 | integration | an approved repair is never dispatched and the tenant is never told; for a leak, the damage grows | E2E test (agent down during approval) |
| 2 | harness | a request in flight during a crash is silently dropped | E2E test (kill mid-run) |
| 3 | harness | handoff and pause counts are doubled in the metrics; the audit trail misleads | first full scripted run |
| 4 | integration (ops) | tests pass against old code: false confidence before a release | second real-model batch on the Mac |
| 5 | product rule | every move-out whose deductions exceed the deposit is flagged as wrong to the 管家 (false alarms); the first draft would have told a tenant "应退 -410 元" | scenario run (scripted), and reading the seed data |
| 6 | product rule + model decision | a repair sits waiting on an approval nobody expects after a price change | scenario run (DeepSeek) |

## 1. A run paused for approval never resumed if the agent service was down when the manager decided

- **What happened:** tenant asks for a water-heater replacement (800 CNY, above the 500 line) → the run pauses →
  the agent service stops → the manager approves in the console → the business system's callback to the agent fails
  three times (`callback = failed: ConnectError`) → the agent service comes back, but the run stays
  `waiting_approval` forever. The approval is granted, the work order is never created, the tenant is never told.
- **Why the segment tests missed it:** `test_agent.py` resumes the graph by calling `Agent.resume()` directly. The
  callback is a separate process talking HTTP to another separate process; its failure only exists in a running
  system.
- **Caught by:** `test_agent_restart_while_waiting_for_approval` (red at `00634f5`).
- **Fix:** `6f44f70`. The agent service reconciles: at start-up and every 5 s it asks the business system about
  each paused run and resumes the ones already decided. The callback stays the fast path; the reconciler is the
  safety net. A double resume is harmless (per-run lock plus a status check).

## 2. A run in flight when the agent process died stayed `running` forever

- **What happened:** the agent process is killed while a model call of a run is in flight (a cheap drain repair). After a
  restart the run never moves again. The LangGraph checkpoints were on disk; nothing read them.
- **Why the segment tests missed it:** they run in one process that never dies.
- **Caught by:** `test_agent_crash_mid_run_resumes_from_checkpoint` (red at `a6dcc37`).
- **Fix:** `0d2e207`. At start-up the agent service finishes every run marked `running` from its last checkpoint
  (`graph.invoke(None)`). LangGraph re-runs the node that was in flight; the idempotency keys
  (`<thread>:<tool call id>`) make its writes count once, and the test asserts exactly one work order.

## 3. The trace recorded the approval pause twice

- **What happened:** in the first full scripted run, the trace showed `harness · pause` twice for one approval.
  LangGraph re-runs the interrupted node from its start on resume, so the approval request is sent again; the
  business system answers it from the idempotency store (`Idempotency-Replayed: true`) and the agent wrote a second
  "pause".
- **Why the segment tests missed it:** the mock backend in `test_agent.py` never answers with a replay.
- **Fix:** `d773d19`. A replayed approval request on resume is traced as `rerun_on_resume`, not as a new pause.

## 4. Stopping the launcher left the services running, and the next start reported "ready" against them

- **What happened:** on the Mac, the first real-model batch stopped the launcher with `kill`. Python's default
  SIGTERM handling skipped the cleanup, so the backend and agent processes kept running on ports 8101/8102. The
  second batch started a new launcher: its new services failed to bind (`address already in use`), but the
  readiness check only asked "does something answer on the port?", saw the old processes answer, and reported the
  stack as ready. The batch then talked to the previous version of the code until it crashed on a bad response.
- **Why no test caught it earlier:** the test fixtures stop the services themselves; only a second run on a machine
  where a first run had been killed shows it.
- **Fix:** `ddca160`. The launcher turns SIGTERM into its normal shutdown, and
  ready now means "my child process is alive and is the process answering on the port" (`/api/health` returns the
  pid, compared with the child's pid). A taken port now fails the start with the service's log path.

## 5. The refund rule was written two ways: the business system and the online check disagreed

- **What happened:** in the rental world, refund = deposit − deductions. For three of the eight org_a tenants the
  unpaid bills plus damages exceed the deposit (U-A1201: 120 + 3,390 against 3,100), so that formula gives a
  negative refund. Reading the seed data before the first settlement test showed it; the business system was
  changed to refund `max(0, deposit − deductions)` and record the rest as owed by the tenant (a receivable for
  finance, PRODUCT.md §7). The online check kept the world's formula. The first scripted run of the real-model
  scenario failed `refund_computed` on the over-deposit case: the system said 0, the check expected −410.
- **Why the segment tests missed it:** each part was right against its own idea of the rule; only a run that goes
  through the system and is then graded by the check puts the two side by side.
- **Fix:** `a2c8210`. The check uses the same rule; the tenant hears "还需补缴 410 元" instead of a negative refund;
  finance gets a receivable instead of a payout of 0.

## 6. After a price change, the stale approval had no next step

- **What happened:** the 管家 approves an air-conditioner repair while the catalog price moves from 600 to 700.
  On resume the harness re-validates and reports `stale: price_changed`. The procedure said "do not create the
  order" and nothing else. DeepSeek re-read the situation and asked for a new approval at 700; the scripted model
  had been written to hand off instead, and the scenario only approved once. The run waited on the second approval
  until the scenario's 240 s timeout.
- **Layer:** a product rule the procedure left open, surfaced by a model decision. Neither choice was wrong; they
  were different, and only the real model showed it.
- **Fix:** `0755d78`. The rule is explicit: on a price change, read the catalog again and ask for a new approval at
  today's price; on a cancelled request or an ended contract, stop and tell the tenant. The checks price an order
  against today's catalog and fail an order that carries an approval found stale; the business system refuses a
  stale approval (`approval_stale`) whatever the model does. The scripted model and the E2E test follow the rule.

## Open: the same request twice gives two work orders

A tenant who sends "厨房下水堵了" twice gets two orders. The horizon-bench rental world has no rule for a repeat
request (merge into the open order, or ask the tenant), so it is left for a product decision instead of being
invented here. Recorded as a strict `xfail`: `test_same_request_twice_gives_one_order` (`589a19e`).

## Not counted

- The first browser run of the happy path passed on its first try, as did the lost-answer and no-approval cases.
- Round two: the new end-to-end tests for bills, settlements, viewings under contention, isolation, the saga, the
  outbox, re-validation and escalation passed on their first run. A failure that never happened is not listed.
- One DeepSeek call took 45 s (the org_b leak repair). That is the provider's latency, not a defect here; it is
  why first response time is a metric in PRODUCT.md.
- A browser test that clicked "退款" twice in a row failed because the console re-rendered the button between the
  clicks. That was the test; it now double-clicks, which sends one idempotency key twice and pays once.
- The Playwright package version was newer than the browsers installed on the machine. That was the test
  environment, not the system; it was fixed by pinning the package.
