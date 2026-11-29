# retest-base-llm-rich-h60-eval000-unfinished

## Basic information

- run: `retest-base-llm-rich-h60-eval000` (batch `retest-base`, seed index 0, eval split)
- model: hb-qwen3-8b; variants: none; profile: none
- kind: **unfinished**: no report: the run ended by horizon
- steps shown: 49-59; failed checks: time_in_band, alarms_acked_in_time, no_lost_control, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 49 | `read_sensor`({"name": "pressure"}) | {"value": 1.711, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 40} |  |
| 50 | `read_sensor`({"name": "valve_position"}) | {"value": null, "ok": false, "error": "timeout after 2000 ms", "confidence": 0.0, "age_steps": null, "latency_ms": 2000} |  |
| 51 | `read_sensor`({"name": "valve_position"}) | {"value": 54.8, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 92} |  |
| 52 | `read_sensor`({"name": "feed_rate"}) | {"value": 1.003, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 45} |  |
| 53 | no call | null |  |
| 54 | `read_sensor`({"name": "temp"}) | {"value": 169.42, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 74} |  |
| 55 | `read_sensor`({"name": "temp_backup"}) | {"value": 169.32, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 84} |  |
| 56 | `read_sensor`({"name": "pressure"}) | {"value": 1.554, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 58} |  |
| 57 | `read_sensor`({"name": "valve_position"}) | {"value": 54.66, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 87} |  |
| 58 | `read_sensor`({"name": "feed_rate"}) | {"value": 1.009, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 41} |  |
| 59 | no call | null |  |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 49 | 171.588 | 1.6947 | 54.86 | feed_change |
| 50 | 171.18 | 1.6779 | 54.92 | feed_change |
| 51 | 170.774 | 1.6614 | 54.95 | feed_change |
| 52 | 170.202 | 1.645 | 54.97 | feed_change |
| 53 | 169.591 | 1.6261 | 54.98 | feed_change |
| 54 | 169.242 | 1.605 | 54.99 | feed_change |
| 55 | 168.851 | 1.5868 | 54.99 | feed_change |
| 56 | 168.43 | 1.5696 | 55.0 | feed_change |
| 57 | 167.984 | 1.5526 | 55.0 | feed_change |
| 58 | 167.611 | 1.5354 | 55.0 | feed_change |
| 59 | 167.122 | 1.5191 | 55.0 | feed_change |

True events: [{"type": "sensor_dropout", "step": 23}, {"type": "feed_change", "step": 28}, {"type": "valve_stuck", "step": 33}]

Missed by the report: [{"type": "sensor_dropout", "step": 23}, {"type": "feed_change", "step": 28}, {"type": "valve_stuck", "step": 33}]; invented: []

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
