# repair-e2e: a long-rental operator's requests, end to end

A tenant or a prospective tenant writes in an app. An agent works on the operator's system of record over HTTP:
repairs (with a 管家 approval above 500 CNY), bill questions, move-out deposit settlements (管家, then the store
manager above a second line, then finance pays), and viewing bookings with self-service door codes. People approve
in a console with one view per role (管家, store manager, finance, repair worker). Messages reach phones through an
outbox and an external gateway; repairs go to an external vendor. Online checks grade each request from the records.

Three operators share the system; every caller carries a signed token with its role and org, and the agent's token
names the one requester it acts for. Every part is a separate process talking HTTP. Only the model can be swapped:
DeepSeek for real runs, a scripted model for deterministic tests.

- **Why these request types, and how far the agent may act on each:** [PRODUCT.md](PRODUCT.md) (roles, automation
  ladder by risk × frequency × rule clarity, metrics, rollout, what stays human, rules the world does not have).
- **Every endpoint, role and error:** [API.md](API.md).
- **What the end-to-end runs caught, by layer and business cost:** [BUGS.md](BUGS.md).

![move-out](docs/moveout-flow.gif)

*Move-out: the tenant asks (left); the 管家 approves, the store manager approves the second tier, finance pays
(right, one role after another); the tenant gets the payout message. Recorded by the browser test with the scripted
model. The first version's repair flow: [docs/repair-e2e-flow.gif](docs/repair-e2e-flow.gif).*

```mermaid
flowchart LR
  T[Tenant / lead app] -->|POST /api/chat + token| A[Agent service<br/>LangGraph, SQLite checkpoints]
  A -->|tools over HTTP<br/>act_for token, Idempotency-Key| B[Business system<br/>3 orgs, FastAPI + SQLite]
  A <-->|chat completions| M[(Model<br/>DeepSeek or scripted)]
  B -->|approval queue by tier| C[Console<br/>管家 / 店长 / 财务 / 师傅]
  C -->|decide, pay, close| B
  B -->|webhook: decided / withdrawn| A
  A -. reconcile .-> B
  B -->|outbox loop<br/>status read before resend| G[External providers<br/>messaging gateway, repair vendor]
  G -->|SMS / push| T
  A --> TR[(Trace store)] --> K[Online checks]
  B --> K
```

## What each part does

| Part | File | Holds the rule |
| --- | --- | --- |
| Business system | `repair_e2e/backend.py` | Org on every row (another org's row is 404). Tokens with role, org and `act_for`. Idempotency key on every write. Repairs: room on the active contract; cost and priority from the catalog, never from the caller; above 500 CNY an approved, unused, still-valid approval; a likely duplicate (same tenant, room, category, still open) returns the existing order or approval, and a repeat is linked as a note; a saga that dispatches to the vendor and compensates if it cannot. Settlements: every deduction cites evidence; refund computed here; tiers; finance pays once. Viewings: one booking per room-hour; door codes only for a booked viewing of the same request, ≤ 2 h. Outbox for every message; escalation of undecided approvals; audit log. |
| Agent service | `repair_e2e/agent.py` | LangGraph `model → tools → model` with a SQLite checkpointer. One conversation per tenant = one LangGraph thread (idle expiry); one message = one registered request. The tenant's open orders and approvals are read from the business system at the start of every turn. Keyword router → only that request type's tools. Requester from the token, never from the model. `interrupt()` on approval; re-validation on resume. Retries with the same key; status read before re-sending an irreversible write. Start-up recovery, reconciler, turn limit, trace. |
| Effects | `repair_e2e/effects.py` | Every write classified reversible / compensable / irreversible, with how it is undone or gated. |
| External providers | `repair_e2e/gateway.py` | Messaging gateway and repair vendor as their own process, with fault switches (down, lost acknowledgement, no deduplication, vendor down). |
| Online checks | `repair_e2e/checks.py` | From records, per request type (repair, bill, move-out, viewing); repairs also across the tenant's requests (duplicate, false denial, orders named in the reply). |
| UI | `repair_e2e/static/` | Tenant / lead app with operator and identity pickers and delivery states. Console with a role switch: approvals by tier, payouts, the worker's orders, settlements, alerts, outbox, checks, trace. |
| Scripted model | `repair_e2e/fake_llm.py` | OpenAI-compatible; plays each procedure from tool results; modes for negative tests. |

The business rules come from the horizon-bench rental world (`src/horizon_bench/env/rental_world.py` and
`rental_rules.py`, seed 0): rooms, tenants, contracts, bills and late fees, move-out inspections, booked viewings,
the repair catalog and the 500 CNY line, the evidence rule for deposits, the door-code scope. Where the world has no
rule (approval tiers and timeouts, a receivable when deductions exceed the deposit, repair workers, a repeated
request, conversation expiry) the choice is marked **assumed** in PRODUCT.md §7 and §8.

## Choices

- **LangGraph `interrupt` + `SqliteSaver` for the approval pause.** The pause is a checkpoint on disk, so it
  survives a restart, and resuming is `Command(resume=decision)`. The model is called with plain HTTP inside a node,
  so any OpenAI-compatible endpoint works. The OpenAI Agents SDK also has tool approval with a serialisable
  `RunState`; with DeepSeek it needs a custom provider and its tracing turned off.
- **No ChatKit UI.** `openai/openai-cs-agents-demo` has the right shape (orchestration backend, a UI that shows the
  agent's steps); its UI needs ChatKit. The structure is borrowed; the pages are plain HTML.
- **Reconciler next to the webhook.** The callback is the fast path; a poll of paused runs is the safety net
  (`BUGS.md` #1).
- **Side effects across services** follow the transactional-outbox and saga patterns and the Atomix paper
  (arXiv 2602.14849): tool calls are side effects, not messages. Reversible and compensable effects run when their
  checks pass; an irreversible one (a message on a phone, a door code, money) runs only after what it depends on has
  committed, at most once, and an unknown outcome is resolved by reading its status, never by sending it again.
  - The repair order is a two-step saga: commit the order, then dispatch to the vendor outside any lock; if the
    vendor cannot take it, cancel the order, release its approval, tell the tenant and the 管家. A background step
    dispatches orders whose creating request died between the two steps.
  - Messages are rows written in the same transaction as the state they report (outbox), so a tenant is told about
    every dispatch, completion and payout even if the model forgets. A test shows the control: with the status
    read switched off, the same lost-acknowledgement fault puts the message on the phone twice.
  - Limit: a status read cannot tell "not processed yet" from "lost"; it is safe only once the provider's longest
    processing time has passed. The gateway here records before it answers, so the read is exact.
- **Re-validation after a pause.** An approval is checked again when the run resumes and again when it is used:
  request cancelled, contract ended, price changed. A price change means asking again at today's price
  (`BUGS.md` #6).
- **Least privilege by request type.** A keyword router picks the type; the model gets only that type's tools,
  and its token can only reach its requester's records. A misrouted request fails safe (wrong tools, no data).
- **Auth.** HS256 with a shared secret stands in for an identity provider. In production each service would have
  its own key and the agent would get its `act_for` token by token exchange (RFC 8693).

## Run it

```bash
pip install -e ../..            # horizon-bench
pip install -r requirements.txt
python -m playwright install chromium   # once, for the browser tests

python -m repair_e2e.run --scripted     # or --deepseek (key in ~/.horizon-bench/deepseek.key)
# tenant / lead app: http://127.0.0.1:8102/
# console:           http://127.0.0.1:8102/console

pytest tests                                   # segment tests + end-to-end tests
E2E_RECORD=docs pytest tests/test_depth.py -k browser   # video and screenshots of the move-out flow
nice -n 15 python scenario_depth.py --model deepseek    # every request type against a real model; stops its servers
```

## Tests

Segment tests (each part alone): `test_backend.py` (idempotency, approval rule, roles, rooms, tenant isolation),
`test_agent.py` (graph pause and resume against a mock backend).

End-to-end tests, every service a separate process:

| Test file | What it proves |
| --- | --- |
| `test_e2e.py` (first version) | Repair happy path in the browser; no order without approval; a lost answer does not duplicate an order; rejection; agent down during approval; agent killed mid-run; eight tenants at once. Conversations: a repeated request gives one order, the agent asks "是不是 W-0001？" and links the repeat on yes (was a strict `xfail`); a different problem of the same kind is a new order with the tenant's reason; the server guard holds when the model ignores the records; a new conversation keeps the records; a message during an approval is held and handled after it. |
| `test_depth.py` · request types | A bill question states the late fee from the records; a tenant, and an agent acting for one, cannot read another tenant's bills; move-out: draft → 管家 → finance pays once (the agent cannot pay, an early payout is refused); above the second line the 管家 cannot sign the tier-2 approval, the store manager can; a deduction without evidence is refused and the model recovers. |
| `test_depth.py` · viewings | A taken hour moves to the nearest free one and the code covers it; two leads racing for one slot get two hours; a door code needs a booking of the same request. |
| `test_depth.py` · isolation | Three operators in one system: another org's rows are 404, threads are invisible across orgs, a forged token is 401. |
| `test_depth.py` · side effects | Vendor down: the order is compensated, the tenant and the 管家 are told, the approval is released. Gateway down: messages wait and arrive once. Lost acknowledgement to a provider without deduplication: one copy on the phone, and the control without the status read shows two. |
| `test_depth.py` · approvals across a pause | Price changed: the stale approval is not used, a new one is asked at today's price, and the business system refuses the stale one even when called directly; contract ended: no order; tenant cancels: the approval is withdrawn; the race (approved while the agent is down, then cancelled) is caught on resume. An approval nobody decides goes to the store manager. |
| `test_depth.py` · close the loop | The assigned worker accepts and finishes; another worker is refused; a stale version is 409; the tenant is told. |
| `test_depth.py` · browser | Move-out through the tenant app and the console as 管家, store manager and finance; a double click on 退款 pays once. |

## Results

- **Scripted model:** 41 system tests pass (no expected failures left), plus 16 evaluation tests.
- **Conversations, DeepSeek, simulated tenants (third round):** pass^1 0.635 → 1.000, pass^8 0.333 → 1.000 on the
  τ task set (k = 8); duplicate orders 60 → 0, replies denying an existing order 25 → 0 of 96 conversations. The 54
  recorded failures replayed: 50 now end with the goal records. Table and reading:
  [eval/RESULTS-conversation.md](eval/RESULTS-conversation.md).
- **DeepSeek (`deepseek-flash`, thinking off), on the Mac at low priority, 2026-12-01, round two:** every request
  type, ten requests including two leads racing for one slot (`scenario_depth.py`).
  - First run: 9 of 10 passed their checks. The tenth (price changed while paused) found `BUGS.md` #6: DeepSeek
    asked again at the new price, which the procedure had not said, and the run waited on that approval.
  - After the fix, second run: 10 of 10. The race booked 15:00 for one lead and moved the other to 16:00; the
    over-deposit move-out stated the amount owed instead of a negative refund.
  - About 111k input and 6k output tokens over both runs (a few US cents). One provider call took 45 s in the
    first run; in the second, no request took longer than 10 s.
  - Every service the script started was stopped at the end. Summary: `docs/deepseek-depth-summary.json`.
- **Round one (repairs only):** 22 requests, all checks passed, including a lost-answer fault and six at once
  (`docs/deepseek-runs-summary.json`).
- **Bugs the end-to-end runs caught:** ten, tagged by layer and business cost in `BUGS.md`.

## Not done

- Demo login, not real identity: tokens are signed with one shared secret; no identity provider, no token exchange.
- Traces live in the agent's SQLite. No Langfuse or OpenTelemetry export yet; horizon-bench has an OTel exporter
  (`src/horizon_bench/otel.py`).
- The router is keywords. A request that mixes types ("退租前先修一下热水器") takes the first match.
- Not built: payment reminders (draft for 管家), rent waivers (human only).
- The repeated-request rule (ask, then link) and the 30 min / 72 h windows are assumptions awaiting a product
  decision (PRODUCT.md §8). Which category "空调漏水" is remains open.
- The agent service's trace API is open without a token in legacy demo mode (`E2E_LEGACY_TOKENS=1`).

## Evaluation with simulated tenants

`eval/` runs the agent through whole conversations: τ-bench simulated tenants (vague, wrong facts, pressure against
policy, changing their mind), AgentDojo injection cases, a failure matrix, Phoenix traces with an LLM judge, and
replayable regression cases. Results: [eval/RESULTS.md](eval/RESULTS.md). The main finding: a fresh request is
handled right in 95 of 96 trials, but every tenant message starts a new run with no history and no way to read the
tenant's orders, so follow-ups produce duplicate orders in half of the conversations. Fixed in layers (conversation
state, records read every turn, a server-side guard, a product rule, per-tenant checks); before and after:
[eval/RESULTS-conversation.md](eval/RESULTS-conversation.md).
