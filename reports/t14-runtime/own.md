# T14 backend A: own runtime on Postgres, fault suite

Written by scripts/t14_faults.py. 4 workers, one outbox sender, lease 3.0 s, times scaled 10x down (fake model latency median about 0.11 s). Pass = no task lost, no task failed, no logical duplicate side effect. Stage v1 = claim, lease, fencing, one transaction per step, outbox and sender; v2 = approvals, model outage backoff, database drop, row-level security; v3 = the reactor deadline adapter.

| fault | stage | tasks | done | lost | failed | injections | effects | duplicate deliveries (same key) | logical duplicates | stale writes refused | resume p50 s | resume p95 s | throughput tasks/s | mean task latency s | pass | note |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F0 no fault | v1 | 100 | 100 | 0 | 0 | 0 | 344 | 0 | 0 | 0 |  |  | 2.15 | 27.42 | True |  |
| F1 kill -9 a worker | v1 | 100 | 100 | 0 | 0 | 8 | 373 | 0 | 0 | 0 | 3.28 | 3.57 | 2.07 | 27.8 | True |  |
| F2 zombie (SIGSTOP past the lease) | v1 | 100 | 100 | 0 | 0 | 4 | 351 | 0 | 0 | 3 | 3.93 | 30.18 | 1.86 | 31.15 | True |  |
| F3 crash after send (outbox + key) | v1 | 100 | 100 | 0 | 0 | 3 | 370 | 3 | 0 | 0 |  |  | 2.01 | 26.54 | True |  |
| F3 control: direct send, no key | v1 | 100 | 100 | 0 | 0 | 6 | 376 | 0 | 6 | 0 |  |  | 1.99 | 28.61 | False | negative control |

Code we wrote for this backend: 1038 non-blank lines (src/horizon_bench/runtime/, schema included). Processes to operate: Postgres, workers, one sender.
