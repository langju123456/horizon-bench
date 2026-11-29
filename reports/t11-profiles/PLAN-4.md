# T11 round 4: the automatic tuning loop, `hb tune` (committed before any run)

**What runs**: `hb tune` (`src/horizon_bench/tune.py`) on DeepSeek Flash, thinking disabled, horizon 60, harness
`full` (`tool_hint` + `deadline`), **dev seeds 0-19 only**, starting from an empty profile. The proposer is
`deepseek-v4-pro`, one JSON chat call per iteration. `--verify-runs 3`, `--max-iters 4`.

Per iteration: digests of the current profile's failing dev runs (failed checks, onset, raw calls and results
around it, missed and invented report events), the schema, the middleware registry and earlier attempts go to the
proposer; it returns a whole profile, a target check and target seeds. The candidate must parse, pass the lint
and change something; it then runs on all 20 dev seeds and twice more on the targeted seeds. Kept only if the
targeted check passes in all three runs on at least one targeted seed, no outcome is significantly worse on dev
(exact McNemar, p < 0.05) and fixed >= broken summed over outcomes; otherwise rolled back. One line per iteration
in `reports/t11-profiles/tune/ds-tune-flash/tune-log.jsonl`.

**Afterwards, only if a change was kept**: the final profile against no profile on eval seeds 120-149, never run
before (`ds-flash-full-150` and `ds-flash-full-tuned`), judged as in rounds 1-3. The proposer never sees eval
runs.

Expected cost about $1 for the loop and $0.4 for the eval check.
