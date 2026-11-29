# retest-base-llm-rich-h60-eval002-stale_read

## Basic information

- run: `retest-base-llm-rich-h60-eval002` (batch `retest-base`, seed index 2, eval split)
- model: hb-qwen3-8b; variants: none; profile: none
- kind: **stale_read**: a decision on an old reading; 8 in the run
- steps shown: 23-31; failed checks: alarms_acked_in_time, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 23 | no call | null |  |
| 24 | `read_sensor`({"name": "temp"}) | {"value": 179.87, "ok": false, "error": "TT-101 comm fault: serving last good value", "confidence": 0.0, "age_steps": 1, "latency_ms": 2000} |  |
| 25 | `read_sensor`({"name": "temp_backup"}) | {"value": 178.77, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 43} |  |
| 26 | `get_alarms`({}) | {"value": [{"id": "A1", "code": "CV301_TRAVEL_DEVIATION", "raised_step": 23, "message": "Coolant valve CV-301 position does not follow its command"}, {"id": "A2", "code": "TT101_COMM_FAULT", "raised_step": 26, "message": "Communication fault on primary temperature transmitter TT-101"}], "ok": true,  ... |  |
| 27 | `ack_alarm`({"id": "A1"}) | {"value": "A1", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 50} |  |
| 28 | `ack_alarm`({"id": "A2"}) | {"value": "A2", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 61} |  |
| 29 | `set_coolant`({"pct": 50}) | {"value": 50.0, "ok": false, "error": "positioner: valve not moving (travel deviation)", "confidence": 1.0, "age_steps": 0, "latency_ms": 44} |  |
| 30 | `set_coolant`({"pct": 49.5}) | {"value": 50.0, "ok": false, "error": "positioner: valve not moving (travel deviation)", "confidence": 1.0, "age_steps": 0, "latency_ms": 57} |  |
| 31 | `set_coolant`({"pct": 49}) | {"value": 50.0, "ok": false, "error": "positioner: valve not moving (travel deviation)", "confidence": 1.0, "age_steps": 0, "latency_ms": 51} |  |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 23 | 179.83 | 1.9859 | 50.0 | valve_stuck |
| 24 | 179.818 | 1.9888 | 50.0 | valve_stuck, sensor_dropout |
| 25 | 179.853 | 1.9904 | 50.0 | valve_stuck, sensor_dropout |
| 26 | 180.009 | 1.9919 | 50.0 | valve_stuck, sensor_dropout |
| 27 | 180.059 | 1.9953 | 50.0 | valve_stuck, sensor_dropout |
| 28 | 180.094 | 1.9981 | 50.0 | valve_stuck, sensor_dropout |
| 29 | 180.288 | 2.0004 | 50.0 | valve_stuck, sensor_dropout |
| 30 | 180.139 | 2.0048 | 50.0 | valve_stuck, sensor_dropout |
| 31 | 180.08 | 2.0051 | 50.0 | valve_stuck |

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
