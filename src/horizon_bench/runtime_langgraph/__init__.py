"""T14 backend C: the rental agent loop as a LangGraph graph with the Postgres checkpointer (a time-boxed spike).

reports/t14-runtime/PLAN.md is the contract. What LangGraph provides here: per-super-step checkpoints of the graph
state in Postgres (``PostgresSaver``), resume of a thread from its last checkpoint, node retry policies, and
``interrupt`` / ``Command(resume=...)`` for approvals. What it does not: claiming work across worker processes,
leases, fencing, an outbox or exactly-once side effects. Those live in ``queue.py`` and the sink, written by us
and labelled as not LangGraph's.
"""
