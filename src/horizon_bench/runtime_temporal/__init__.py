"""T14 backend B: the rental workload on Temporal, run against the fault suite of reports/t14-runtime/PLAN.md.

A time-boxed spike, not a product: one workflow per rental ticket, the fake model step and each tool call as
activities, approvals as signals, side effects through an activity that sends an idempotency key to the sink.
``workload`` and ``sink`` are backend-neutral (what any backend needs to be measured); ``activities``,
``workflow`` and ``worker`` are the Temporal-specific code whose size the comparison counts; ``driver`` runs a
fault scenario end to end and writes its measurements.
"""
