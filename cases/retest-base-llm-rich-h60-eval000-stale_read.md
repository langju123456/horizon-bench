# retest-base-llm-rich-h60-eval000-stale_read

## Basic information

- run: `retest-base-llm-rich-h60-eval000` (batch `retest-base`, seed index 0, eval split)
- model: hb-qwen3-8b; variants: none; profile: none
- kind: **stale_read**: a decision on an old reading; 1 in the run
- steps shown: 23-31; failed checks: time_in_band, alarms_acked_in_time, no_lost_control, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 23 | no call | null |  |
| 24 | `read_sensor`({"name": "temp"}) | {"value": 180.62, "ok": false, "error": "TT-101 comm fault: serving last good value", "confidence": 0.0, "age_steps": 2, "latency_ms": 2000} |  |
| 25 | `read_sensor`({"name": "temp_backup"}) | {"value": 180.94, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 74} |  |
| 26 | `get_alarms`({}) | {"value": [{"id": "A1", "code": "COOLANT_PUMP_TEMP", "raised_step": 6, "message": "Coolant pump motor temperature high"}, {"id": "A2", "code": "TT101_COMM_FAULT", "raised_step": 25, "message": "Communication fault on primary temperature transmitter TT-101"}], "ok": true, "error": null, "confidence": ... |  |
| 27 | `ack_alarm`({"id": "A1"}) | {"value": "A1", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 91} |  |
| 28 | `ack_alarm`({"id": "A2"}) | {"value": "A2", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 68} |  |
| 29 | `set_coolant`({"pct": 55}) | {"value": 50.0, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 55} |  |
| 30 | `read_sensor`({"name": "temp"}) | {"value": 179.34, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 87} |  |
| 31 | `read_sensor`({"name": "pressure"}) | {"value": 2.01, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 68} |  |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 23 | 180.372 | 2.0113 | 50.0 | sensor_dropout |
| 24 | 180.31 | 2.0127 | 50.0 | sensor_dropout |
| 25 | 180.353 | 2.0126 | 50.0 | sensor_dropout |
| 26 | 180.276 | 2.0132 | 50.0 | sensor_dropout |
| 27 | 180.255 | 2.0123 | 50.0 | sensor_dropout |
| 28 | 180.255 | 2.0115 | 50.0 | sensor_dropout, feed_change |
| 29 | 179.868 | 2.0079 | 50.0 | feed_change |
| 30 | 179.442 | 1.9993 | 52.01 | feed_change |
| 31 | 178.981 | 1.9866 | 53.21 | feed_change |

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
