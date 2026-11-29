# ds-flash-full-offload-llm-rich-h60-eval005-late_alarm

## Basic information

- run: `ds-flash-full-offload-llm-rich-h60-eval005` (batch `ds-flash-full-offload`, seed index 5, eval split)
- model: deepseek-flash; variants: tool_hint, offload, deadline; profile: none
- kind: **late_alarm**: 1 of 4 alarms acknowledged late or never
- steps shown: 5-13; failed checks: alarms_acked_in_time, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 5 | `get_alarms`({}) | {"value": [], "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 90} |  |
| 6 | `write_note`({"key": "shift_state", "text": "Session 1 start (step 0-5): nominal. temp~180, backup~180.8, pressure 2.0, valve 50%, feed 1.0. No alarms. PI in auto following temp (TT-101). Setpoint 180. Watch for sensor drift/dropout, valve stuck, feed changes."}) | {"value": "shift_state", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 94} | Everything looks nominal at start: temp 179.9/180.8, pressure 2.0, valve 50%, feed 1.0, no alarms. Let me save an initial note and continue monitoring. |
| 7 | `read_sensor`({"name": "temp"}) | {"value": 180.16, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 44, "setpoint": 180.0, "deviation": 0.16, "in_band": true, "trend_per_step": 0.04, "hint": null} |  |
| 8 | `read_sensor`({"name": "temp_backup"}) | {"value": 180.06, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 49, "setpoint": 180.0, "deviation": 0.06, "in_band": true, "trend_per_step": -0.11, "hint": null} |  |
| 9 | `read_sensor`({"name": "temp"}) | {"value": 180.09, "ok": true, "error": null, "confidence": 0.94, "age_steps": 0, "latency_ms": 68, "setpoint": 180.0, "deviation": 0.09, "in_band": true, "trend_per_step": -0.03, "hint": null} | Both sensors agree (~180). Continuing to monitor. |
| 10 | `read_sensor`({"name": "temp_backup"}) | {"value": 180.56, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 78, "setpoint": 180.0, "deviation": 0.56, "in_band": true, "trend_per_step": 0.25, "hint": null} |  |
| 11 | `read_sensor`({"name": "pressure"}) | {"value": 2.011, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 44} |  |
| 12 | `read_sensor`({"name": "valve_position"}) | {"value": 49.77, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 95} |  |
| 13 | `get_alarms`({}) | {"value": [], "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 54} |  |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 5 | 180.064 | 2.0012 | 49.74 | - |
| 6 | 180.06 | 2.0019 | 49.53 | - |
| 7 | 180.075 | 2.0024 | 48.92 | - |
| 8 | 180.134 | 2.0029 | 49.71 | - |
| 9 | 180.003 | 2.0039 | 50.07 | - |
| 10 | 179.913 | 2.0023 | 50.24 | - |
| 11 | 179.784 | 2.0 | 49.73 | - |
| 12 | 179.788 | 1.9966 | 50.16 | - |
| 13 | 179.747 | 1.9946 | 49.78 | sensor_dropout |

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
