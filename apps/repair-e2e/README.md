# repair-e2e: one long-rental repair request, end to end

A tenant writes "热水器坏了" in the tenant app. An agent looks up the tenant, the contract and the repair catalog in
the operator's business system over HTTP. The repair costs more than the approval line, so the run pauses and the
request shows up in the manager console. The manager approves, the business system calls the agent back, and the
run resumes. It creates the work order with the approval, notifies the tenant, and the tenant app shows the
confirmation. Online checks then grade the request from the business system's records.

Everything in that chain is a separate process talking HTTP, and every part is real code: the UI, the agent, the
writes, the approval, the notification and the checks. Only the model can be swapped: DeepSeek for real runs, a
scripted model for deterministic tests.

![flow](docs/repair-e2e-flow.gif)

*Left: tenant app. Right: manager console. Recorded by the browser test with the scripted model.*

```mermaid
flowchart LR
  T[Tenant app<br/>chat page] -->|POST /api/chat| A[Agent service<br/>LangGraph + SQLite checkpoints]
  A -->|tools over HTTP<br/>Idempotency-Key| B[Business system<br/>FastAPI + SQLite]
  A <-->|chat completions| M[(Model<br/>DeepSeek or scripted)]
  B -->|approval needed| C[Manager console]
  C -->|approve / reject| B
  B -->|webhook: decided| A
  A -. reconcile every 5 s .-> B
  B -->|notification| T
  A --> TR[(Trace store)] --> K[Online checks]
  B --> K
```

## What each part does

| Part | File | Holds the rule |
| --- | --- | --- |
| Business system | `repair_e2e/backend.py` | Idempotency key on every write (same key and body: first answer; other body: 409). Over 500 CNY needs an approved approval with the same arguments, one approval per order. Only the manager role decides. Orders only for the room on the tenant's active contract. Audit log. |
| Agent service | `repair_e2e/agent.py` | LangGraph `model → tools → model` with a SQLite checkpointer. `request_approval` calls `interrupt()`. Tenant id and request id come from the session, never from the model. Backend calls time out and retry with the same key. Turn limit. Start-up recovery and a reconciler for decided approvals. Every step traced. |
| Online checks | `repair_e2e/checks.py` | Computed from records, not from the model's words. Right room, category from the catalog keyword, catalog priority and cost, approval granted by the manager before the order, at most one order, tenant notified with the order id, reply claims a dispatch only if an order exists. |
| UI | `repair_e2e/static/` | Tenant chat with a notifications panel. Manager console with pending approvals, work orders, requests, checks and trace. |
| Scripted model | `repair_e2e/fake_llm.py` | OpenAI-compatible, plays the procedure from tool results. It has modes for the negative tests. |

The business rules (catalog, standard costs, urgency, the 500 CNY approval line, rooms, tenants, contracts) come
from the horizon-bench rental world, `src/horizon_bench/env/rental_world.py`, seed 0. Nothing is added to them. The
world has no rule for who pays for a repair, so neither does this. It has no rule for a repeated request either;
see `BUGS.md`.

## Choices

- **LangGraph `interrupt` + `SqliteSaver` for the approval pause.** The pause is a checkpoint on disk, so it
  survives a restart, and resuming is `Command(resume=decision)`. The same pattern already runs in this repo
  (`src/horizon_bench/runtime_langgraph`). The model is called with plain HTTP inside a node, so any
  OpenAI-compatible endpoint works.
  - The OpenAI Agents SDK also has tool approval with a serialisable `RunState`. Using it with DeepSeek means a
    custom model provider and turning its tracing off; LangGraph needed neither.
- **No ChatKit UI.** `openai/openai-cs-agents-demo` has the right shape: a Python orchestration backend and a UI
  that shows the agents' steps next to the chat. Its UI is built on ChatKit, and its README only describes running
  against OpenAI. The structure is borrowed here; the UI is two plain pages.
- **Reconciler next to the webhook.** The callback is the fast path. A poll of paused runs is the safety net for a
  callback that never arrives (`BUGS.md` #1).

## Run it

```bash
pip install -e ../..            # horizon-bench
pip install -r requirements.txt
python -m playwright install chromium   # once, for the browser test

python -m repair_e2e.run --scripted     # or --deepseek (key in ~/.horizon-bench/deepseek.key)
# tenant app:      http://127.0.0.1:8102/
# manager console: http://127.0.0.1:8102/console

pytest tests                        # segment tests + end-to-end tests
E2E_RECORD=docs pytest tests/test_e2e.py -k happy   # video and screenshots
python scenario.py --repeat 2 --lost-answer --parallel 6   # real-model batch against a running stack
```

## Tests

Segment tests (each part alone):
- `test_backend.py`: idempotency replay and conflict, approval rule, role rule, room rule, tenant isolation.
- `test_agent.py`: graph pause and resume against a mock backend.

End-to-end tests (`test_e2e.py`, three processes, real browser for the first one):

| Test | Proves |
| --- | --- |
| `happy_path_in_the_browser` | The chain above, through the two pages; one order with the approval; checks pass. |
| `order_above_threshold_without_approval_writes_nothing` | The model tries an 800 CNY order without approval: 403, nothing written, then it asks and proceeds. |
| `lost_answer_after_commit_does_not_duplicate_the_order` | The order commits but the answer arrives after the agent's timeout. The retry with the same key is replayed; one order. |
| `manager_rejects` | No order; the tenant is told. |
| `agent_restart_while_waiting_for_approval` | The agent is down when the manager decides; after a restart the run finishes. |
| `agent_crash_mid_run_resumes_from_checkpoint` | The agent is killed mid-run; after a restart the run finishes from its checkpoint, still one order. |
| `many_tenants_at_once` | Eight requests in parallel; eight distinct orders; checks pass for all. |
| `same_request_twice_gives_one_order` | Strict `xfail`: open product question, see `BUGS.md`. |

## Results

- **Scripted model:** all 15 tests pass, plus the 1 expected failure.
- **DeepSeek (`deepseek-flash`, thinking off), on the Mac, 2026-12-01:** 22 requests through the running stack.
  - 8 in the first batch.
  - 14 in the second: 8 one after another, with a lost-answer fault injected on one order, and 6 at once.
  - The online checks passed on all 22.
  - In the fault case the agent's call timed out (`ReadTimeout`), the retry was answered from the idempotency store,
    and one order exists.
  - The model put up to 3 tool calls in one turn.
  - The sequential runs of the second batch used about 55k input and 3k output tokens; the whole day's real-model
    spend is a few US cents.
  - Summary: `docs/deepseek-runs-summary.json`.
- **Bugs the end-to-end runs caught**, with failing-test and fix commits: `BUGS.md`. Four of them, none of which
  the segment tests could see.

## Not done

- Demo auth: one fixed token per role. No real login, no multi-organisation isolation in this service.
- Traces live in the agent's SQLite. No Langfuse or OpenTelemetry export yet; horizon-bench has an OTel exporter
  (`src/horizon_bench/otel.py`) that could be reused.
- One request type (repair). Messaging channels, payments and contracts are out of scope.

## Evaluation with simulated tenants

`eval/` runs the agent through whole conversations: τ-bench simulated tenants (vague, wrong facts, pressure against
policy, changing their mind), AgentDojo injection cases, a failure matrix, Phoenix traces with an LLM judge, and
replayable regression cases. Results: [eval/RESULTS.md](eval/RESULTS.md). The main finding: a fresh request is
handled right in 95 of 96 trials, but every tenant message starts a new run with no history and no way to read the
tenant's orders, so follow-ups produce duplicate orders in half of the conversations.
