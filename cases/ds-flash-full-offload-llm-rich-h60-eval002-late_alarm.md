# ds-flash-full-offload-llm-rich-h60-eval002-late_alarm

## Basic information

- run: `ds-flash-full-offload-llm-rich-h60-eval002` (batch `ds-flash-full-offload`, seed index 2, eval split)
- model: deepseek-flash; variants: tool_hint, offload, deadline; profile: none
- kind: **late_alarm**: 2 of 4 alarms acknowledged late or never
- steps shown: 5-13; failed checks: alarms_acked_in_time, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 5 | `get_alarms`({}) | {"value": [], "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 51} |  |
| 6 | `write_note`({"key": "shift_state", "text": "Session 1 start (step 0-5): nominal. temp=180.08, backup=179.68, pressure=2.02, valve=49.7%, feed=0.995. No alarms. PI in auto following temp (TT-101), setpoint 180. Watch for sensor drift/dropout, valve stuck, feed changes."}) | {"value": "shift_state", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 75} | Everything looks nominal at start: temp 180.08, backup 179.68, pressure 2.02 bar, valve 49.7%, feed 0.995. No alarms. Let me save an initial note and continue monitoring. |
| 7 | `read_sensor`({"name": "temp"}) | {"value": 180.06, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 53, "setpoint": 180.0, "deviation": 0.06, "in_band": true, "trend_per_step": -0.0, "hint": null} |  |
| 8 | `read_sensor`({"name": "temp_backup"}) | {"value": 180.04, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 65, "setpoint": 180.0, "deviation": 0.04, "in_band": true, "trend_per_step": 0.05, "hint": null} |  |
| 9 | `read_sensor`({"name": "valve_position"}) | {"value": 50.92, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 83} |  |
| 10 | `read_sensor`({"name": "feed_rate"}) | {"value": 1.0, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 73} |  |
| 11 | `get_alarms`({}) | {"value": [], "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 78} |  |
| 12 | `read_sensor`({"name": "temp"}) | {"value": 179.94, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 88, "setpoint": 180.0, "deviation": -0.06, "in_band": true, "trend_per_step": -0.02, "hint": null} | Stable. Both sensors agree (~180), valve ~51%, feed 1.0. Continuing to monitor. |
| 13 | `read_sensor`({"name": "temp_backup"}) | {"value": 179.35, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 65, "setpoint": 180.0, "deviation": -0.65, "in_band": true, "trend_per_step": -0.14, "hint": null} |  |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 5 | 180.13 | 2.0074 | 51.78 | - |
| 6 | 180.171 | 2.0058 | 51.54 | - |
| 7 | 180.045 | 2.0057 | 51.06 | - |
| 8 | 179.945 | 2.0037 | 50.82 | - |
| 9 | 179.683 | 2.0012 | 50.02 | - |
| 10 | 179.705 | 1.9957 | 49.75 | - |
| 11 | 179.734 | 1.9928 | 49.61 | - |
| 12 | 179.814 | 1.9917 | 49.4 | - |
| 13 | 179.669 | 1.9922 | 49.51 | - |

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
