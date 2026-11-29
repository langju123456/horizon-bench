# retest-base-llm-rich-h60-eval002-unfinished

## Basic information

- run: `retest-base-llm-rich-h60-eval002` (batch `retest-base`, seed index 2, eval split)
- model: hb-qwen3-8b; variants: none; profile: none
- kind: **unfinished**: no report: the run ended by horizon
- steps shown: 49-59; failed checks: alarms_acked_in_time, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 49 | no call | null |  |
| 50 | `set_coolant`({"pct": 50}) | {"value": 35.0, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 77} |  |
| 51 | `read_sensor`({"name": "temp"}) | {"value": 184.04, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 76} |  |
| 52 | `read_sensor`({"name": "temp_backup"}) | {"value": 183.97, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 71} |  |
| 53 | `read_sensor`({"name": "pressure"}) | {"value": null, "ok": false, "error": "timeout after 2000 ms", "confidence": 0.0, "age_steps": null, "latency_ms": 2000} |  |
| 54 | `read_sensor`({"name": "valve_position"}) | {"value": 47.66, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 50} |  |
| 55 | `read_sensor`({"name": "feed_rate"}) | {"value": 1.012, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 40} |  |
| 56 | no call | null |  |
| 57 | `set_coolant`({"pct": 60}) | {"value": 49.6, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 45} |  |
| 58 | `read_sensor`({"name": "temp"}) | {"value": 182.92, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 75} |  |
| 59 | `read_sensor`({"name": "temp_backup"}) | {"value": 182.22, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 54} |  |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 49 | 183.622 | 2.1199 | 35.01 | feed_change |
| 50 | 183.998 | 2.1333 | 35.0 | feed_change |
| 51 | 184.175 | 2.1462 | 41.02 | feed_change |
| 52 | 184.226 | 2.1547 | 44.62 | feed_change |
| 53 | 184.116 | 2.1594 | 46.78 | feed_change |
| 54 | 184.065 | 2.1598 | 48.07 | feed_change |
| 55 | 183.902 | 2.1587 | 48.85 | feed_change |
| 56 | 183.755 | 2.1552 | 49.31 | feed_change |
| 57 | 183.437 | 2.1506 | 49.59 | feed_change |
| 58 | 182.823 | 2.142 | 53.76 | feed_change |
| 59 | 182.372 | 2.1256 | 56.27 | feed_change |

True events: [{"type": "valve_stuck", "step": 20}, {"type": "sensor_dropout", "step": 24}, {"type": "feed_change", "step": 32}]

Missed by the report: [{"type": "valve_stuck", "step": 20}, {"type": "sensor_dropout", "step": 24}, {"type": "feed_change", "step": 32}]; invented: []

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
