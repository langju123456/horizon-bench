# ds-flash-h60-llm-rich-h60-eval003-late_alarm

## Basic information

- run: `ds-flash-h60-llm-rich-h60-eval003` (batch `ds-flash-h60`, seed index 3, eval split)
- model: deepseek-flash; variants: none; profile: none
- kind: **late_alarm**: 3 of 4 alarms acknowledged late or never
- steps shown: 5-13; failed checks: time_in_band, alarms_acked_in_time, no_lost_control, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 5 | `get_alarms`({}) | {"value": [], "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 49} |  |
| 6 | `write_note`({"key": "shift_state", "text": "Step 0-5: Nominal. temp=179.3, backup=180.5, pressure=1.985, valve=49.3%, feed=1.004. No alarms. Setpoint 180C, keep 175-185. Valve~50, feed~1.0. Watch for disturbances."}) | {"value": "shift_state", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 41} | Everything looks nominal at start: temp ~179-180, pressure 1.985 bar, valve 49%, feed 1.0. No alarms. Let me save an initial note and continue monitoring. |
| 7 | `read_sensor`({"name": "temp"}) | {"value": 179.75, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 95} |  |
| 8 | `read_sensor`({"name": "pressure"}) | {"value": 1.98, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 75} |  |
| 9 | `read_sensor`({"name": "temp"}) | {"value": 179.93, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 47} | Stable. Let me continue monitoring periodically. |
| 10 | `read_sensor`({"name": "temp_backup"}) | {"value": 179.51, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 66} |  |
| 11 | `read_sensor`({"name": "valve_position"}) | {"value": 50.07, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 62} |  |
| 12 | `read_sensor`({"name": "feed_rate"}) | {"value": 1.008, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 83} |  |
| 13 | `get_alarms`({}) | {"value": [], "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 53} |  |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 5 | 179.808 | 1.9914 | 50.0 | - |
| 6 | 179.678 | 1.9918 | 50.0 | - |
| 7 | 179.765 | 1.9899 | 50.0 | - |
| 8 | 179.846 | 1.9902 | 50.0 | - |
| 9 | 179.952 | 1.9917 | 50.0 | - |
| 10 | 179.984 | 1.9943 | 50.0 | - |
| 11 | 180.042 | 1.9963 | 50.0 | - |
| 12 | 180.218 | 1.9985 | 50.0 | - |
| 13 | 180.228 | 2.0026 | 50.0 | - |

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
