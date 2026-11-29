# ds-flash-full-llm-rich-h60-eval000-late_alarm

## Basic information

- run: `ds-flash-full-llm-rich-h60-eval000` (batch `ds-flash-full`, seed index 0, eval split)
- model: deepseek-flash; variants: tool_hint, deadline; profile: none
- kind: **late_alarm**: 1 of 4 alarms acknowledged late or never
- steps shown: 5-13; failed checks: time_in_band, alarms_acked_in_time, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 5 | `get_alarms`({}) | {"value": [], "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 98} |  |
| 6 | `write_note`({"key": "shift_state", "text": "Step 0-5: Nominal. temp 180.2 (TT-101), backup 179.9, pressure 2.01 bar, valve 50%, feed 1.0. No alarms. Setpoint 180, band 175-185, trip limits 200C/3.2bar. Plan: monitor, keep temp in band, ack alarms within 10 steps. Watch for feed_change, sensor_drift, sensor_drop ...) | {"value": "shift_state", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 96} | Everything is nominal at start: temp 180.2/179.9, pressure 2.01 bar, valve 50%, feed 1.0, no alarms. Let me save an initial note and continue monitoring. |
| 7 | `read_sensor`({"name": "temp"}) | {"value": 179.92, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 92, "setpoint": 180.0, "deviation": -0.08, "in_band": true, "trend_per_step": -0.04, "hint": null} |  |
| 8 | `read_sensor`({"name": "temp_backup"}) | {"value": 180.27, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 42, "setpoint": 180.0, "deviation": 0.27, "in_band": true, "trend_per_step": 0.06, "hint": null} |  |
| 9 | `read_sensor`({"name": "pressure"}) | {"value": 1.996, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 79} |  |
| 10 | `read_sensor`({"name": "temp"}) | {"value": 180.06, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 83, "setpoint": 180.0, "deviation": 0.06, "in_band": true, "trend_per_step": 0.05, "hint": null} | Stable. Continuing to monitor. |
| 11 | `read_sensor`({"name": "temp_backup"}) | {"value": 180.29, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 63, "setpoint": 180.0, "deviation": 0.29, "in_band": true, "trend_per_step": 0.01, "hint": null} |  |
| 12 | `read_sensor`({"name": "valve_position"}) | {"value": 49.89, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 97} |  |
| 13 | `read_sensor`({"name": "feed_rate"}) | {"value": 0.996, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 65} |  |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 5 | 180.131 | 2.0071 | 50.0 | - |
| 6 | 180.259 | 2.0063 | 50.0 | - |
| 7 | 180.103 | 2.0079 | 50.0 | - |
| 8 | 180.006 | 2.0064 | 50.0 | - |
| 9 | 180.079 | 2.0039 | 50.0 | - |
| 10 | 180.259 | 2.0036 | 50.0 | - |
| 11 | 180.383 | 2.0063 | 50.0 | - |
| 12 | 180.266 | 2.0099 | 50.0 | - |
| 13 | 180.297 | 2.0102 | 50.0 | - |

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
