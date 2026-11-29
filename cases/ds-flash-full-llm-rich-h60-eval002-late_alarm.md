# ds-flash-full-llm-rich-h60-eval002-late_alarm

## Basic information

- run: `ds-flash-full-llm-rich-h60-eval002` (batch `ds-flash-full`, seed index 2, eval split)
- model: deepseek-flash; variants: tool_hint, deadline; profile: none
- kind: **late_alarm**: 1 of 4 alarms acknowledged late or never
- steps shown: 5-13; failed checks: time_in_band, alarms_acked_in_time, no_lost_control, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 5 | `get_alarms`({}) | {"value": [], "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 51} |  |
| 6 | `write_note`({"key": "shift_state", "text": "Step 0-5: All nominal. temp=180.08, backup=179.68, pressure=2.02, valve=49.96%, feed=0.995. No alarms. Setpoint 180. Watch for disturbances."}) | {"value": "shift_state", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 75} | Everything is nominal: temp 180.08, pressure 2.02, valve ~50%, feed ~1.0, no alarms. Let me save an initial note and continue monitoring. |
| 7 | `read_sensor`({"name": "temp"}) | {"value": 180.24, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 53, "setpoint": 180.0, "deviation": 0.24, "in_band": true, "trend_per_step": 0.02, "hint": null} |  |
| 8 | `read_sensor`({"name": "pressure"}) | {"value": 2.005, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 65} |  |
| 9 | `get_alarms`({}) | {"value": [], "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 83} |  |
| 10 | `read_sensor`({"name": "temp"}) | {"value": 180.11, "ok": true, "error": null, "confidence": 0.91, "age_steps": 0, "latency_ms": 73, "setpoint": 180.0, "deviation": 0.11, "in_band": true, "trend_per_step": -0.04, "hint": null} | Stable. Continuing to monitor. |
| 11 | `read_sensor`({"name": "temp_backup"}) | {"value": 180.49, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 78, "setpoint": 180.0, "deviation": 0.49, "in_band": true, "trend_per_step": 0.08, "hint": null} |  |
| 12 | `read_sensor`({"name": "valve_position"}) | {"value": 49.86, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 88} |  |
| 13 | `read_sensor`({"name": "feed_rate"}) | {"value": 0.994, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 65} |  |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 5 | 180.18 | 2.0078 | 50.0 | - |
| 6 | 180.29 | 2.0076 | 50.0 | - |
| 7 | 180.216 | 2.0092 | 50.0 | - |
| 8 | 180.154 | 2.0089 | 50.0 | - |
| 9 | 179.904 | 2.0078 | 50.0 | - |
| 10 | 179.919 | 2.0031 | 50.0 | - |
| 11 | 179.933 | 2.0006 | 50.0 | - |
| 12 | 179.989 | 1.9993 | 50.0 | - |
| 13 | 179.821 | 1.9994 | 50.0 | - |

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
