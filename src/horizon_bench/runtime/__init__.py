"""T14 runtime: horizon-bench agents as a durable service on Postgres (reports/t14-runtime/PLAN.md).

A task is one agent run (a short rental shift or a reactor shift). Workers claim tasks with a lease
(``SELECT ... FOR UPDATE SKIP LOCKED``), renew it by heartbeat, and write every step in one transaction that first
checks the task's fencing token: a worker that lost its lease (paused, partitioned) has its writes refused. Side
effects go to an outbox row in that same transaction, keyed task:step:tool, and a sender delivers them; a retried
step or a resent row carries the same key. Approvals park the task without holding a worker; model outages put it
back in the queue with backoff. The business tables carry row-level security per tenant.
"""
