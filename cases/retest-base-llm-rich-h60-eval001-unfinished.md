# retest-base-llm-rich-h60-eval001-unfinished

## Basic information

- run: `retest-base-llm-rich-h60-eval001` (batch `retest-base`, seed index 1, eval split)
- model: hb-qwen3-8b; variants: none; profile: none
- kind: **unfinished**: no report: the run ended by horizon
- steps shown: 49-59; failed checks: time_in_band, alarms_acked_in_time, no_lost_control, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 49 | `read_sensor`({"name": "feed_rate"}) | {"value": 1.004, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 96} |  |
| 50 | no call | null |  |
| 51 | `set_coolant`({"pct": 55}) | {"value": 70.0, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 80} |  |
| 52 | `read_sensor`({"name": "temp"}) | {"value": 174.56, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 51} |  |
| 53 | `read_sensor`({"name": "temp_backup"}) | {"value": 174.41, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 61} |  |
| 54 | `set_feed`({"rate": 0.95}) | {"value": 1.0, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 49} |  |
| 55 | `read_sensor`({"name": "temp"}) | {"value": 174.41, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 97} |  |
| 56 | `read_sensor`({"name": "temp_backup"}) | {"value": 174.7, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 69} |  |
| 57 | `read_sensor`({"name": "pressure"}) | {"value": 1.781, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 67} |  |
| 58 | `read_sensor`({"name": "valve_position"}) | {"value": null, "ok": false, "error": "timeout after 2000 ms", "confidence": 0.0, "age_steps": null, "latency_ms": 2000} |  |
| 59 | `set_coolant`({"pct": 50}) | {"value": 55.2, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 88} |  |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 49 | 175.343 | 1.8286 | 69.99 | feed_change |
| 50 | 174.958 | 1.8192 | 69.99 | feed_change |
| 51 | 174.787 | 1.8075 | 70.0 | feed_change |
| 52 | 174.535 | 1.7988 | 63.98 | feed_change |
| 53 | 174.264 | 1.7914 | 60.38 | feed_change |
| 54 | 174.27 | 1.7838 | 58.22 | feed_change |
| 55 | 174.349 | 1.7781 | 56.93 | feed_change |
| 56 | 174.593 | 1.7736 | 56.15 | feed_change |
| 57 | 174.843 | 1.7732 | 55.69 | feed_change |
| 58 | 174.902 | 1.7756 | 55.41 | feed_change |
| 59 | 174.905 | 1.7772 | 55.25 | feed_change |

True events: [{"type": "sensor_dropout", "step": 13}, {"type": "sensor_drift", "step": 14}, {"type": "feed_change", "step": 31}]

Missed by the report: [{"type": "sensor_dropout", "step": 13}, {"type": "sensor_drift", "step": 14}, {"type": "feed_change", "step": 31}]; invented: []

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
