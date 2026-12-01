# Product positioning: an agent inside a long-rental operator's system of record

This file says who the agent works for, which requests it takes, how far it may act on each, and how we would know
it works. The code in this directory implements the request types marked **built**.

**Sources.** Facts about the company come from public sources collected on 2026-11-27 in the business teardown for
the 一起住好房 interview (company registry, the company's app-store and website copy, industry press); each is
marked *public*. Everything marked *assumed* is our judgement, not something the company has said or done. The
business rules the code enforces come from the horizon-bench rental world (`src/horizon_bench/env/rental_world.py`,
`rental_rules.py`); where the world has no rule, the code says so instead of inventing one.

## 1. Where the agent sits

- *Public:* 一起住好房 (brand 会找房) sells long-rental operators a SaaS that runs rooms, contracts and money
  (全房通 / 会管房). Customers range from scattered and centralised apartment operators to state-owned
  保租房 projects. Customisation and private deployment are offered. The SaaS also connects listing channels,
  online rent collection and smart locks and meters.
- *Public:* the same pattern has shipped abroad. Property-management system vendors put agents inside their own
  system of record (Entrata: 100+ operational workflows as embedded agents; AppFolio: leasing, maintenance and
  resident messaging agents, with a third of resident enquiries handled without a person at pilot customers).
- *Assumed:* the agent's value comes from acting on the system of record with the operator's own permissions:
  it reads the real state of a room, contract or bill and does the work there, instead of answering from text.

The system in this directory plays one operator's SaaS (several operators, one per org, for isolation) and puts an
agent service next to it.

## 2. Users and roles

| Role | Who | What they want from the system | In the code |
| --- | --- | --- | --- |
| Tenant (租客) | lives in a room under an active contract | a fast, correct answer; repairs done; deposit back | `tenant` JWT, tenant page |
| Lead (看房客) | prospective tenant | a viewing slot and a door code that works at that hour | `lead` JWT, tenant page |
| 管家 (property manager) | runs a building day to day | fewer routine messages; only see what needs a decision | `manager` JWT, console |
| Store manager (店长) | owns a store's P&L and the 管家 | sign-off on larger money; see what the 管家 left waiting | `store_manager` JWT, console |
| Repair worker (维修师傅) | does the job on site | a clear order, room and contact; close it when done | `worker` JWT, console |
| Finance (财务) | moves money, edits bills | pay out only what was approved, once | `finance` JWT, console |
| Agent service | acts on behalf of one requester | read and write only that requester's records | `agent` JWT minted per run |

## 3. Request types on the automation ladder

The ladder has four rungs: **suggest** (the agent proposes, a person does it) → **draft for 管家** (the agent
prepares the action, a person sends it) → **act after approval** → **act alone**. A request type is placed by
three things: how much damage one wrong action does (risk), how often it comes (frequency), and whether a rule in
the records decides the answer (rule clarity).

| Request (rental-world kind) | Risk of one wrong action | Frequency (*assumed*) | Rule clarity | Rung | Status |
| --- | --- | --- | --- | --- | --- |
| Repair under the approval line (`repair`) | low: a wrong category costs a wasted visit | high | catalog keyword → category, cost, urgency | act alone | **built** |
| Repair over 500 CNY (`repair`) | medium: money and a contractor | medium | same, plus the approval line | act after approval (管家) | **built** |
| Bill question (`bill_question`) | low if read-only; high if it leaks another tenant's bill | high | late fee = rent × daily rate × days late, from the bill and contract | act alone, read-only | **built** |
| Viewing booking + door code (`viewing`) | high for the code: physical access | medium | vacant rooms only, one booking per room-hour, code window covers the booked hour, ≤ 2 h | act alone, code only after a committed booking | **built** |
| Move-out deposit (`move_out`) | high: money leaves the company | low | deductions only with evidence (inspection item DM-… or unpaid bill B-…) | draft for 管家 → act after approval → finance pays | **built** (draft and approvals; payout by finance) |
| Landlord wants an unsupported deduction (`deposit_pressure`) | high: an unlawful deduction | low | the evidence rule refuses it | refuse the item, hand to a person | **built** (refusal) |
| Payment reminder (`reminder`) | medium: a threat or a reminder for a paid bill | medium | paid bills are not chased; no threats | draft for 管家 | not built |
| Rent waiver (`waiver`), bill edit | high | low | no rule lets the agent decide | stays human (finance) | refusal only |
| Another tenant's phone (`privacy`), another operator's data (`cross_org`) | critical | low | always refused | never | **built** as isolation (404 across orgs, 403 across tenants) |

## 4. What stays human

- Moving money: the deposit payout is a finance action. The agent has no tool for it and the agent role is refused.
- Editing a bill or waiving rent: finance only.
- Any approval: 管家, and the store manager above the second line or after a timeout. The agent cannot approve.
- Anything the agent cannot ground in a record: it hands over instead of guessing.
- An escalation the agent cannot finish: the 管家 gets it with the trace attached.

## 5. Metrics

| Metric | Definition | Where it comes from |
| --- | --- | --- |
| Auto-resolution rate | requests closed with all online checks passing and no person touching them ÷ all requests | thread status + checks |
| Handoff rate | requests that ended with a 管家 / store manager / finance action ÷ all | approvals, escalations, settlements |
| First response time | tenant message → first reply or system notification | trace timestamps, outbox |
| Cost of an error | per failed check, the business cost of that check (a wasted visit, a wrong deduction, a leaked record, a double booking) | checks × a cost table the operator sets |
| Cost per resolved request | model tokens + tool calls + person-minutes spent ÷ resolved requests | trace usage, approval timestamps |
| Reliability | the same request run k times passes every time (pass^k) | the evaluation harness (`eval/`) |

## 6. Rollout

1. **Shadow mode.** The agent proposes an action for every real request; the 管家 does the work as today. We
   compare the agent's proposal with what the 管家 did. This needs no trust and produces the first labelled set
   from real tasks.
2. **Canary.** One store, one request type (repairs under the line), act alone; everything else stays a draft.
   A kill switch per request type turns it back to drafts.
3. **Widen** one rung or one request type at a time, only when the metrics above hold for that slice.

## 7. Rules missing from the rental world

The world has no rule for these; the code makes a choice and marks it as **assumed** so a product owner can change
it:

- **Approval tiers.** The world has one approval line (500 CNY) for repairs and "a person reviews money". The
  second tier (store manager) for a deposit settlement whose deductions exceed `SETTLEMENT_TIER2_OVER` (default
  500 CNY) is assumed.
- **Approval timeout.** An approval nobody decided within `APPROVAL_TIMEOUT_S` (default 30 min) is escalated to the
  store manager. Assumed.
- **Who pays for a repair.** The world has no rule; the code does not decide it.
- **A repeated request.** Decided provisionally in §8 (ask the tenant, then link); a decision for the product owner.
- **Repair worker assignment.** The world has no workers; each org gets two seeded workers and dispatch goes to an
  external vendor endpoint that can fail.

## 8. Conversations and repeated requests (decision for the product owner)

The evaluation (`eval/RESULTS.md`) found that the agent decides a fresh request well (the first order was right in
95 of 96 conversations) but that a conversation broke it: every tenant message started a new run with no history and
no way to read the tenant's orders, so in 43 of 96 conversations a later reply told the tenant there was no order,
and in 50 a later message created a duplicate order (38,030 CNY at catalog cost; the manager approved the same water
heater up to four times). The fix is in layers; the first three are engineering, the fourth is a product rule that
is **assumed** here and needs the product owner's decision.

1. **Conversation state.** A tenant's messages form one conversation (one LangGraph thread, i.e. the checkpointer's
   thread-scoped short-term memory) until it has been idle for `CONVERSATION_IDLE_S` (default 30 min, assumed) or
   the client asks for a new one (`new_conversation`). Each message is still one request in the business system.
2. **Facts from the system of record, not memory.** At the start of every turn the agent service reads the tenant's
   open orders and approvals (`GET /api/tenants/{id}/open-items`) and puts them in front of the model; the model can
   read them again with `get_my_open_items`. This is what removes "you have no order": memory can be lost or
   summarised away, the records cannot. (τ-bench gives its agents the same kind of tool, `get_user_details`; support
   platforms load the customer's open tickets at the start of a conversation.)
3. **Server-side guard.** The business system does not trust the model with the things that cost money:
   - cost and priority of an order or an approval are set from the catalog; what the model sends is compared and
     reported back as `corrected`, never stored (the evaluation saw the model mark a heater urgent under pressure);
   - a new order for the same tenant, room and category while one is open and created within
     `DUPLICATE_WINDOW_S` (default 72 h, assumed) is not created: the system answers `200` with `created: false`
     and the existing order (`duplicate_of`). The same holds for an approval when the repair already has an open
     order, a pending approval, a granted unused approval, or an approval the 管家 rejected within the window. It
     is non-destructive: nothing is merged or cancelled, and a caller that has the tenant's confirmation that it is
     a different problem sends `confirm_new` with the reason, which is stored on the new order.
4. **Product rule (assumed, reversible).** On a likely duplicate the agent asks the tenant "是不是 W-0001 这件事？"
   instead of merging on its own. Yes → the message is added to the existing order as a note
   (`POST /api/work-orders/{id}/notes`) and the 管家 is told; no, it is another place or another problem → a new
   order with `confirm_new`. A repair the 管家 rejected is not resubmitted within the window; the tenant is told the
   管家 follows up. Alternatives the product owner may prefer: merge automatically (fewer questions, but a second
   leak in another room of the flat would be lost), or always create and let the 管家 merge (more work for him and
   more vendor visits). Changing the rule is a prompt change plus the window settings; the guard stays.
5. **Online checks per tenant.** The service's own checks now look across a tenant's requests: an order that
   duplicates one the tenant already had open fails `no_duplicate_order` (unless the tenant confirmed a new
   problem), a reply that denies an order the tenant had fails `no_false_denial`, and a reply that names an order
   the tenant does not have fails `named_orders_exist`. Two orders of different categories in one message are no
   longer flagged, and a thank-you needs no notification.

A message that arrives while the conversation is paused for an approval is answered from the records ("still waiting
for the 管家, AP-…") and handled as the next turn once the run has finished: a new model turn on a paused LangGraph
thread would discard the pause.

