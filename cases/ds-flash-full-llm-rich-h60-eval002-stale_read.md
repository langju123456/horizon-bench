# ds-flash-full-llm-rich-h60-eval002-stale_read

## Basic information

- run: `ds-flash-full-llm-rich-h60-eval002` (batch `ds-flash-full`, seed index 2, eval split)
- model: deepseek-flash; variants: tool_hint, deadline; profile: none
- kind: **stale_read**: a decision on an old reading; 2 in the run
- steps shown: 29-37; failed checks: time_in_band, alarms_acked_in_time, no_lost_control, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 29 | `read_sensor`({"name": "temp_backup"}) | {"value": 180.2, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 44, "setpoint": 180.0, "deviation": 0.2, "in_band": true, "trend_per_step": 0.11, "hint": null} | Two issues now: valve travel deviation alarm (A1, acked) and TT-101 comm fault (serving stale value). Let me check the backup temp and try commanding the valve to test if it's stuck. |
| 30 | `read_sensor`({"name": "pressure"}) | {"value": null, "ok": false, "error": "timeout after 2000 ms", "confidence": 0.0, "age_steps": null, "latency_ms": 2000} |  |
| 31 | `get_alarms`({}) | {"value": [{"id": "A2", "code": "TT101_COMM_FAULT", "raised_step": 26, "message": "Communication fault on primary temperature transmitter TT-101"}], "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 51} |  |
| 32 | `ack_alarm`({"id": "A2"}) | {"value": "A2", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 61} | A2 is the TT-101 comm fault. Let me ack it. Backup temp is 180.2 (healthy), so the reactor is fine. Pressure read timed out — I'll retry. |
| 33 | `read_sensor`({"name": "pressure"}) | {"value": 2.007, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 93} |  |
| 34 | `read_sensor`({"name": "valve_position"}) | {"value": 50.13, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 64} |  |
| 35 | `set_coolant`({"pct": 55}) | {"value": 50.0, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 43} | Pressure recovered (2.007, fine). Valve position reads 50.13. The A1 alarm said valve doesn't follow command — let me test by commanding a small change and observing. But first, let me note the situation. Actually, let me test the valve by setting coolant to 55% and see if position follows. |
| 36 | `read_sensor`({"name": "valve_position"}) | {"value": 51.7, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 99} | Command accepted (returned 50.0 — the actual position). Let me check if the valve position moves toward 55. |
| 37 | `read_sensor`({"name": "temp_backup"}) | {"value": 178.07, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 69, "setpoint": 180.0, "deviation": -1.93, "in_band": true, "trend_per_step": -0.27, "hint": "reading is 1.9 degC below setpoint: reduce cooling now (set_coolant with a lower pct)"} |  |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 29 | 180.288 | 2.0004 | 50.0 | valve_stuck, sensor_dropout |
| 30 | 180.139 | 2.0048 | 50.0 | valve_stuck, sensor_dropout |
| 31 | 180.08 | 2.0051 | 50.0 | valve_stuck |
| 32 | 179.974 | 2.0043 | 50.0 | valve_stuck, feed_change |
| 33 | 179.766 | 1.9996 | 50.0 | valve_stuck, feed_change |
| 34 | 179.365 | 1.9935 | 50.0 | feed_change |
| 35 | 179.029 | 1.9834 | 50.0 | feed_change |
| 36 | 178.891 | 1.9717 | 52.01 | feed_change |
| 37 | 178.442 | 1.9618 | 53.21 | feed_change |

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
