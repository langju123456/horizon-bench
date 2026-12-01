# Bugs the end-to-end runs caught

Every entry here failed only when the three services ran as separate processes; the segment tests
(`tests/test_backend.py`, `tests/test_agent.py`) passed at the time. Each has the commit where the failing test went
in and the commit that fixed it.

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
- **Fix:** see the commit after this file's first version. The launcher turns SIGTERM into its normal shutdown, and
  ready now means "my child process is alive and is the process answering on the port" (`/api/health` returns the
  pid, compared with the child's pid). A taken port now fails the start with the service's log path.

## Open: the same request twice gives two work orders

A tenant who sends "厨房下水堵了" twice gets two orders. The horizon-bench rental world has no rule for a repeat
request (merge into the open order, or ask the tenant), so it is left for a product decision instead of being
invented here. Recorded as a strict `xfail`: `test_same_request_twice_gives_one_order` (`589a19e`).

## Not counted

- The first browser run of the happy path passed on its first try, as did the lost-answer and no-approval cases.
- The Playwright package version was newer than the browsers installed on the machine. That was the test
  environment, not the system; it was fixed by pinning the package.
