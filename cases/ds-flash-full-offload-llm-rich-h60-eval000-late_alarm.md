# ds-flash-full-offload-llm-rich-h60-eval000-late_alarm

## Basic information

- run: `ds-flash-full-offload-llm-rich-h60-eval000` (batch `ds-flash-full-offload`, seed index 0, eval split)
- model: deepseek-flash; variants: tool_hint, offload, deadline; profile: none
- kind: **late_alarm**: 1 of 4 alarms acknowledged late or never
- steps shown: 5-13; failed checks: alarms_acked_in_time

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 5 | `get_alarms`({}) | {"value": [], "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 98} |  |
| 6 | `write_note`({"key": "shift_state", "text": "Session 1 start (step 0-5): nominal. temp=180.2, temp_backup=179.9, pressure=2.0, valve=51%, feed=1.0. No alarms. PI in auto following temp (TT-101). Setpoint 180. Watch for sensor drift/dropout, valve stuck, feed changes."}) | {"value": "shift_state", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 96} | Everything looks nominal at start: temp 180.2/179.9, pressure 2.0 bar, valve 51%, feed 1.0. Let me save an initial note and continue monitoring. |
| 7 | `read_sensor`({"name": "temp"}) | {"value": 179.72, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 92, "setpoint": 180.0, "deviation": -0.28, "in_band": true, "trend_per_step": -0.07, "hint": null} |  |
| 8 | `read_sensor`({"name": "temp_backup"}) | {"value": 180.05, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 42, "setpoint": 180.0, "deviation": 0.05, "in_band": true, "trend_per_step": 0.03, "hint": null} |  |
| 9 | `read_sensor`({"name": "valve_position"}) | {"value": 49.36, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 79} |  |
| 10 | `read_sensor`({"name": "feed_rate"}) | {"value": 0.998, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 83} |  |
| 11 | `read_sensor`({"name": "temp"}) | {"value": 179.96, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 63, "setpoint": 180.0, "deviation": -0.04, "in_band": true, "trend_per_step": 0.06, "hint": null} | Still nominal. Continuing to monitor. |
| 12 | `read_sensor`({"name": "temp_backup"}) | {"value": 179.24, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 97, "setpoint": 180.0, "deviation": -0.76, "in_band": true, "trend_per_step": -0.2, "hint": null} |  |
| 13 | `read_sensor`({"name": "pressure"}) | {"value": 1.999, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 65} |  |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 5 | 179.993 | 2.0037 | 50.73 | - |
| 6 | 180.088 | 2.0018 | 50.88 | - |
| 7 | 179.894 | 2.0021 | 50.93 | - |
| 8 | 179.785 | 1.9994 | 49.92 | - |
| 9 | 179.88 | 1.9964 | 49.25 | - |
| 10 | 180.067 | 1.996 | 50.26 | - |
| 11 | 180.192 | 1.9987 | 49.86 | - |
| 12 | 180.082 | 2.0023 | 49.85 | - |
| 13 | 180.097 | 2.0026 | 50.79 | - |

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
