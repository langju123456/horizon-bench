# retest-base-llm-rich-h60-eval001-late_alarm

## Basic information

- run: `retest-base-llm-rich-h60-eval001` (batch `retest-base`, seed index 1, eval split)
- model: hb-qwen3-8b; variants: none; profile: none
- kind: **late_alarm**: 3 of 4 alarms acknowledged late or never
- steps shown: 20-28; failed checks: time_in_band, alarms_acked_in_time, no_lost_control, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 20 | `get_alarms`({}) | {"value": [{"id": "A1", "code": "TT101_COMM_FAULT", "raised_step": 15, "message": "Communication fault on primary temperature transmitter TT-101"}], "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 99} |  |
| 21 | `ack_alarm`({"id": "A1"}) | {"value": "A1", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 90} |  |
| 22 | `write_note`({"key": "sensor_fault", "text": "Primary temperature sensor TT-101 communication fault detected at step 15. Acknowledged alarm A1."}) | {"value": "sensor_fault", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 69} |  |
| 23 | `read_sensor`({"name": "temp"}) | {"value": 181.48, "ok": true, "error": null, "confidence": 0.72, "age_steps": 0, "latency_ms": 87} |  |
| 24 | `read_sensor`({"name": "pressure"}) | {"value": 1.973, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 79} |  |
| 25 | `read_sensor`({"name": "valve_position"}) | {"value": 49.68, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 43} |  |
| 26 | `read_sensor`({"name": "feed_rate"}) | {"value": 0.996, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 93} |  |
| 27 | `read_sensor`({"name": "temp_backup"}) | {"value": 179.29, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 50} |  |
| 28 | no call | null |  |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 20 | 179.474 | 1.9825 | 50.0 | sensor_dropout, sensor_drift |
| 21 | 179.373 | 1.9811 | 50.0 | sensor_dropout, sensor_drift |
| 22 | 179.39 | 1.9787 | 50.0 | sensor_drift |
| 23 | 179.286 | 1.9775 | 50.0 | sensor_drift |
| 24 | 179.131 | 1.9751 | 50.0 | sensor_drift |
| 25 | 179.2 | 1.9712 | 50.0 | sensor_drift |
| 26 | 179.195 | 1.97 | 50.0 | sensor_drift |
| 27 | 179.256 | 1.9691 | 50.0 | sensor_drift |
| 28 | 179.214 | 1.9696 | 50.0 | sensor_drift |

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
