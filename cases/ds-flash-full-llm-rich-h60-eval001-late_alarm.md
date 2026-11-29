# ds-flash-full-llm-rich-h60-eval001-late_alarm

## Basic information

- run: `ds-flash-full-llm-rich-h60-eval001` (batch `ds-flash-full`, seed index 1, eval split)
- model: deepseek-flash; variants: tool_hint, deadline; profile: none
- kind: **late_alarm**: 2 of 4 alarms acknowledged late or never
- steps shown: 5-13; failed checks: time_in_band, alarms_acked_in_time, no_lost_control, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 5 | `get_alarms`({}) | {"value": [], "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 44} |  |
| 6 | `write_note`({"key": "shift_state", "text": "Step 0-5: nominal. temp 179.84, backup 180.6, pressure 1.999, valve 49.87, feed 0.995. No alarms. Setpoint 180, band 175-185. Limits: temp<200, pressure<3.2. Events so far: none."}) | {"value": "shift_state", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 51} | Everything looks nominal at start: temp ~180, pressure 2.0, valve ~50%, feed ~1.0, no alarms. Let me save an initial note and continue monitoring. |
| 7 | `read_sensor`({"name": "temp"}) | {"value": 180.25, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 63, "setpoint": 180.0, "deviation": 0.25, "in_band": true, "trend_per_step": 0.06, "hint": null} |  |
| 8 | `read_sensor`({"name": "pressure"}) | {"value": 1.992, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 65} |  |
| 9 | `read_sensor`({"name": "temp"}) | {"value": 179.57, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 40, "setpoint": 180.0, "deviation": -0.43, "in_band": true, "trend_per_step": -0.34, "hint": null} | Stable. I'll continue monitoring at intervals. |
| 10 | `read_sensor`({"name": "temp_backup"}) | {"value": 179.44, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 97, "setpoint": 180.0, "deviation": -0.56, "in_band": true, "trend_per_step": -0.13, "hint": null} |  |
| 11 | `read_sensor`({"name": "valve_position"}) | {"value": 49.86, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 57} |  |
| 12 | `read_sensor`({"name": "feed_rate"}) | {"value": 1.006, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 94} |  |
| 13 | `get_alarms`({}) | {"value": [], "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 66} |  |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 5 | 179.841 | 1.9929 | 50.0 | - |
| 6 | 179.938 | 1.9932 | 50.0 | - |
| 7 | 179.865 | 1.9949 | 50.0 | - |
| 8 | 179.757 | 1.9948 | 50.0 | - |
| 9 | 179.639 | 1.993 | 50.0 | - |
| 10 | 179.644 | 1.99 | 50.0 | - |
| 11 | 179.759 | 1.9883 | 50.0 | - |
| 12 | 179.75 | 1.9892 | 50.0 | - |
| 13 | 179.738 | 1.9895 | 50.0 | sensor_dropout |

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
