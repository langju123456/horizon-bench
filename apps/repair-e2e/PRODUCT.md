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
- **A repeated request.** The same tenant reporting the same problem twice opens two orders. Merge, ask, or keep
  both is a product decision (see `BUGS.md`).
- **Repair worker assignment.** The world has no workers; each org gets two seeded workers and dispatch goes to an
  external vendor endpoint that can fail.
