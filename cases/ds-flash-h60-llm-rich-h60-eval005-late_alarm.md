# ds-flash-h60-llm-rich-h60-eval005-late_alarm

## Basic information

- run: `ds-flash-h60-llm-rich-h60-eval005` (batch `ds-flash-h60`, seed index 5, eval split)
- model: deepseek-flash; variants: none; profile: none
- kind: **late_alarm**: 1 of 4 alarms acknowledged late or never
- steps shown: 5-13; failed checks: alarms_acked_in_time, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 5 | `get_alarms`({}) | {"value": [], "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 90} |  |
| 6 | `write_note`({"key": "shift_state", "text": "Step 0-5: Nominal. temp=179.9, backup=180.8, pressure=2.0, valve=51%, feed=1.007. No alarms. Setpoint 180C, keep 175-185. Valve ~50%, feed 1.0 nominal."}) | {"value": "shift_state", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 94} | Everything looks nominal at start: temp ~180, pressure 2.0, valve 51%, feed 1.0, no alarms. Let me save an initial note and continue monitoring. |
| 7 | `read_sensor`({"name": "temp"}) | {"value": 180.03, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 44} |  |
| 8 | `read_sensor`({"name": "pressure"}) | {"value": 2.009, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 49} |  |
| 9 | `read_sensor`({"name": "temp"}) | {"value": 179.93, "ok": true, "error": null, "confidence": 0.94, "age_steps": 0, "latency_ms": 68} | Stable. Let me continue monitoring periodically. |
| 10 | `read_sensor`({"name": "temp_backup"}) | {"value": 180.4, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 78} |  |
| 11 | `read_sensor`({"name": "valve_position"}) | {"value": 49.84, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 44} |  |
| 12 | `read_sensor`({"name": "feed_rate"}) | {"value": 1.007, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 95} |  |
| 13 | `get_alarms`({}) | {"value": [], "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 54} |  |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 5 | 179.982 | 1.9994 | 50.0 | - |
| 6 | 179.962 | 1.9993 | 50.0 | - |
| 7 | 179.942 | 1.999 | 50.0 | - |
| 8 | 179.976 | 1.9985 | 50.0 | - |
| 9 | 179.843 | 1.9987 | 50.0 | - |
| 10 | 179.761 | 1.9967 | 50.0 | - |
| 11 | 179.631 | 1.9942 | 50.0 | - |
| 12 | 179.634 | 1.9906 | 50.0 | - |
| 13 | 179.592 | 1.9885 | 50.0 | sensor_dropout |

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
