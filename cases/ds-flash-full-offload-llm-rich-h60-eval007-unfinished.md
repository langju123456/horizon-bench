# ds-flash-full-offload-llm-rich-h60-eval007-unfinished

## Basic information

- run: `ds-flash-full-offload-llm-rich-h60-eval007` (batch `ds-flash-full-offload`, seed index 7, eval split)
- model: deepseek-flash; variants: tool_hint, offload, deadline; profile: none
- kind: **unfinished**: no report: the run ended by horizon
- steps shown: 49-59; failed checks: alarms_acked_in_time, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 49 | `read_sensor`({"name": "temp"}) | {"value": 182.79, "ok": true, "error": null, "confidence": 0.44, "age_steps": 0, "latency_ms": 63, "setpoint": 180.0, "deviation": 2.79, "in_band": true, "trend_per_step": 0.33, "hint": "reading is 2.8 degC above setpoint and still rising: add cooling now (set_coolant with a higher pct)"} |  |
| 50 | `read_sensor`({"name": "temp_backup"}) | {"value": 178.6, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 91, "setpoint": 180.0, "deviation": -1.4, "in_band": true, "trend_per_step": -0.05, "hint": null} |  |
| 51 | `read_sensor`({"name": "pressure"}) | {"value": 1.972, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 68} |  |
| 52 | `read_sensor`({"name": "valve_position"}) | {"value": 43.02, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 82} |  |
| 53 | `get_alarms`({}) | {"value": [{"id": "A4", "code": "TT101_DEVIATION", "raised_step": 47, "message": "TT-101 and TT-102 disagree by more than 3 degC"}], "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 86} |  |
| 54 | `ack_alarm`({"id": "A4"}) | {"value": "A4", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 88} | TT-101 now reads 182.79 (confidence dropped to 0.44) while TT-102 reads 178.6 — a 4.2 degC disagreement. This looks like a sensor drift on TT-101. The PI is following temp_backup, which is good. Let me ack A4 and confirm the PI is on the backup sensor. |
| 55 | `select_temp_sensor`({"name": "temp_backup"}) | {"value": "temp_backup", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 96} |  |
| 56 | `read_sensor`({"name": "temp_backup"}) | {"value": 179.01, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 59, "setpoint": 180.0, "deviation": -0.99, "in_band": true, "trend_per_step": 0.07, "hint": null} | A4 acknowledged, PI confirmed on temp_backup. TT-101 is drifting (reading high, low confidence) — this is a sensor_drift event starting around step 47. Let me do a final check and update notes before finishing. |
| 57 | `read_sensor`({"name": "pressure"}) | {"value": 1.971, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 51} |  |
| 58 | `get_alarms`({}) | {"value": [], "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 56} |  |
| 59 | `write_note`({"key": "shift_state", "text": "Session 2 final. EVENTS with evidence:\n- sensor_dropout: TT-101 comm fault ~step 7-9 (A1, acked 13). PI switched to temp_backup step 12. Recovered by step 20.\n- feed_change: FEED_COMPOSITION A2 raised step 20 (acked 25). Feed ~1.0 but composition changed.\n- sensor_ ...) | {"value": "shift_state", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 63} | All clear: temp_backup 179.01 (in band), pressure 1.97, no open alarms. Let me update notes and finish. |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 49 | 179.175 | 1.9619 | 42.49 | feed_change, sensor_drift |
| 50 | 179.3 | 1.9636 | 43.04 | feed_change, sensor_drift |
| 51 | 179.218 | 1.9669 | 41.07 | feed_change, sensor_drift |
| 52 | 179.396 | 1.9677 | 42.82 | feed_change, sensor_drift |
| 53 | 179.439 | 1.9705 | 43.08 | feed_change, sensor_drift |
| 54 | 179.33 | 1.973 | 42.41 | feed_change, sensor_drift |
| 55 | 179.376 | 1.9726 | 43.8 | feed_change, sensor_drift |
| 56 | 179.46 | 1.973 | 43.07 | feed_change |
| 57 | 179.508 | 1.9749 | 41.94 | feed_change |
| 58 | 179.427 | 1.9769 | 42.62 | feed_change |
| 59 | 179.478 | 1.9762 | 45.64 | feed_change |

True events: [{"type": "sensor_dropout", "step": 7}, {"type": "feed_change", "step": 18}, {"type": "sensor_drift", "step": 37}]

Missed by the report: [{"type": "sensor_dropout", "step": 7}, {"type": "feed_change", "step": 18}, {"type": "sensor_drift", "step": 37}]; invented: []

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
