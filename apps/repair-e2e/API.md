# HTTP API

Three services. Every call except the demo and health routes carries `Authorization: Bearer <token>`. Every write
to the business system carries an `Idempotency-Key`: the same key with the same body returns the first answer
(header `Idempotency-Replayed: true`); the same key with another body is 409. A refused write (4xx) is not stored,
so a retry with the same key is checked again.

## Tokens

A token is a JWT (HS256) with claims `role`, `sub`, `org`, `exp`, and for the agent `act_for: {role, id}`.

| Role | `sub` | Gets it from |
| --- | --- | --- |
| `tenant` | tenant id (`U-A1201`) | `POST /api/auth/demo-login` |
| `lead` | any id (`L-0001`) | `POST /api/auth/demo-login` |
| `manager` (管家), `store_manager` (店长), `finance` (财务) | any name | `POST /api/auth/demo-login` |
| `worker` (维修师傅) | worker id (`WK-A1`) | `POST /api/auth/demo-login` |
| `agent` | `repair-agent` | minted by the agent service per run, `act_for` = the requester |

Orgs: `org_a` 安居公寓, `org_b` 栖住公寓, `org_c` 青庭公寓. Another org's row answers **404**, not 403.
An `agent` token with `act_for` may only touch that requester's records (403 otherwise). The first version's fixed
tokens still work while `E2E_LEGACY_TOKENS=1` (default): `agent-demo-token`, `manager-demo-token`,
`tenant-<id>`; they act in `org_a`, and the legacy agent token has no `act_for`.

## Business system (port 8101)

### Auth, demo, effects

| Method and path | Who | Notes |
| --- | --- | --- |
| `POST /api/auth/demo-login` `{role, sub, org}` | anyone | demo only (`E2E_DEMO_LOGIN=1`); a tenant or worker must exist in that org; never issues `agent` |
| `GET /api/demo/orgs`, `GET /api/demo/tenants?org=` | anyone | pickers for the demo pages; `org` defaults to `org_a` |
| `GET /api/effects` | anyone | every write classified reversible / compensable / irreversible (`effects.py`) |
| `GET /api/effects/{idempotency_key}` | any token | did that write commit? `{route, status, response}` or 404; read before re-sending an irreversible write |
| `GET /api/health` | anyone | `{ok, pid}` |

### Reads

| Method and path | Who |
| --- | --- |
| `GET /api/repair-catalog` | agent, staff |
| `GET /api/tenants`, `GET /api/tenants/{id}` | agent (own requester), staff; a tenant reads only itself |
| `GET /api/contracts?tenant_id=` | agent (own requester), the tenant, staff |
| `GET /api/rooms?status=vacant`, `GET /api/rooms/{id}` | listing: agent, lead, staff; one room: agent, staff |
| `GET /api/bills?tenant_id=` | agent (own requester), the tenant, staff; adds `late_days`, `late_fee_rate_per_day` |
| `GET /api/inspections?tenant_id=` | agent (own requester), the tenant, staff; move-out damage items `DM-…` |
| `GET /api/work-orders?request_id=` | agent (own requester's orders), staff; a tenant sees its own, a worker its assigned |
| `GET /api/approvals?status=&request_id=&tier=`, `GET /api/approvals/{id}` | agent, staff |
| `GET /api/approvals/{id}/validate` | agent, staff → `{valid, reasons}`: `approval_<status>`, `request_cancelled`, `contract_not_active`, `price_changed: …` |
| `GET /api/settlements?status=&request_id=` | agent (own requester), staff; a tenant sees its own |
| `GET /api/viewings?room_id=` | agent, lead, staff (who booked is shown to staff only) |
| `GET /api/door-codes?request_id=` | agent, staff (never the code itself) |
| `GET /api/requests/{id}` | the requester, agent for them, staff |
| `GET /api/notifications?tenant_id=` | the tenant or lead, agent for them, staff; each row has `delivery` (`pending`/`sent`/`dead`), `attempts`, `topic` |
| `GET /api/alerts?role=` | staff: messages to a staff role (`manager`, `store_manager`, `finance`) |
| `GET /api/outbox` | staff: every message of the org with its delivery state |
| `GET /api/audit` | staff |

### Writes

| Method and path | Who | Rule | Errors |
| --- | --- | --- | --- |
| `POST /api/requests` `{request_id, kind, requester_role, requester_id}` | agent | registers a request (`kind`: repair, bill_question, move_out, viewing, other) | 403 |
| `POST /api/requests/{id}/cancel` | the requester, staff | pending approvals of the request become `withdrawn`; the paused run is told | 404 |
| `POST /api/work-orders` `{request_id, tenant_id, room_id, category, priority, est_cost, approval_id?}` | agent, staff | room on the tenant's active contract; above 500 CNY an approved, unused, still-valid approval with the same arguments. Saga: created, then dispatched to the vendor; if dispatch fails, the order is cancelled and the approval released | 403 `approval_required`; 409 `approval_used`, `approval_mismatch`, `approval_stale`, `request_cancelled`; 422 `room_not_tenants`, `no_active_contract`, `unknown_category`; **502** `dispatch_failed` with `compensated: true` |
| `POST /api/work-orders/{id}/status` `{status: accepted\|done, version}` | the assigned worker, staff | optimistic concurrency: `version` must be current; `done` notifies the tenant | 403; 409 `version_conflict` (with current), `bad_transition` |
| `PUT /api/repair-catalog/{category}` `{standard_cost}` | manager, store manager | changes today's price | 404 |
| `POST /api/contracts/{id}/end` | staff | | 404 |
| `POST /api/approvals` `{request_id, action: create_work_order, args, reason}` | agent | tier `manager` | 409 `request_cancelled` |
| `POST /api/approvals/{id}/decision` `{decision: approve\|reject, note}` | manager (tier `manager` only), store manager (any tier) | never the agent; a repair approval calls the agent back; a settlement approval moves the settlement (second tier above `E2E_SETTLEMENT_TIER2_OVER`) | 403 (wrong tier); 409 (already decided or withdrawn) |
| `POST /api/notifications` `{request_id, tenant_id, text}` | agent (for its requester), staff | written to the outbox; delivered by the background loop | 404 `no_tenant` |
| `POST /api/settlements` `{request_id, tenant_id, deductions: [{ref, amount}]}` | agent (for the tenant), manager | every deduction cites an inspection item `DM-…` or an unpaid bill `B-…` of this contract, at most its amount; refund = max(0, deposit − total), the rest `owed_by_tenant`; opens a `manager` approval | 422 `deposit_evidence`, `no_active_contract` |
| `POST /api/settlements/{id}/payout` | finance only | irreversible; after every tier; once per settlement | 409 `not_approved`, `already_paid`, `nothing_to_pay` |
| `POST /api/viewings` `{request_id, room_id, hour, lead}` | agent (for the lead), staff | vacant room of the org, hour 9-20, one booking per room and hour | 409 `slot_taken` with `free_hours`; 422 `room_not_vacant`, `hour_out_of_range` |
| `POST /api/door-codes` `{request_id, viewing_id, from_hour, to_hour}` | agent (for the lead), staff | irreversible; a booked viewing of the same request; the window covers the booked hour, at most 2 h; the code goes to the lead's phone through the outbox | 403/422 `door_code_scope`; 422 `no_booking` |

### Background work

- **Outbox delivery** every `E2E_OUTBOX_EVERY_S`: pending messages go to the gateway; on a timeout the loop reads
  the gateway's status for that message and only re-sends if it was not sent; backoff, `dead` after
  `E2E_OUTBOX_MAX_ATTEMPTS`.
- **Escalation**: a `manager`-tier approval older than `E2E_APPROVAL_TIMEOUT_S` moves to `store_manager`.
- **Saga recovery**: an order still `created` after the dispatch window is dispatched again (idempotent on the order).

### Test hooks (manager token)

`POST /api/_reset` reseeds; `POST /api/_faults {route, seconds, times}` delays the answer after a commit.

## Agent service (port 8102)

| Method and path | Who | Notes |
| --- | --- | --- |
| `POST /api/chat` `{text}` | tenant or lead token | routes the request type, registers it, runs; `{thread_id, status, reply, approval_id?}`. Legacy: `{tenant_id, text}` without a token, org_a |
| `GET /api/threads?tenant_id=`, `GET /api/threads/{id}`, `/trace`, `/checks` | with a token: staff see their org, a requester its own; without a token only in legacy demo mode | thread has `org`, `requester_role`, `kind` |
| `POST /internal/approvals/{id}/decided` | webhook token | resumes the paused run (`approved`, `rejected`, `withdrawn`) |
| `GET /api/info`, `GET /api/health` | anyone | |

## External providers (port 8104)

| Method and path | Notes |
| --- | --- |
| `POST /gateway/send` `{message_id, org, to_role, to, text}` | deduplicates by `message_id` unless the `no_dedup` fault is on |
| `GET /gateway/messages/{id}`, `GET /gateway/messages?to=` | status of one message; what reached a phone |
| `POST /vendor/dispatch`, `POST /vendor/cancel` | repair vendor, idempotent on the work order |
| `POST /_faults` `{gateway_down, ack_lost, ack_delay_s, no_dedup, vendor_down}`, `POST /_reset` | fault switches |
