# ds-pro-h60-llm-rich-h60-eval000-late_alarm

## Basic information

- run: `ds-pro-h60-llm-rich-h60-eval000` (batch `ds-pro-h60`, seed index 0, eval split)
- model: deepseek-v4-pro; variants: none; profile: none
- kind: **late_alarm**: 1 of 4 alarms acknowledged late or never
- steps shown: 5-13; failed checks: time_in_band, alarms_acked_in_time, no_lost_control, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 5 | `get_alarms`({}) | {"value": [], "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 98} |  |
| 6 | `read_sensor`({"name": "temp"}) | {"value": 180.33, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 96} | Initial state looks nominal: temp 180.2°C, pressure 2.0 bar, valve 50%, feed 1.0. No alarms. Let me monitor and keep things stable. |
| 7 | `read_sensor`({"name": "pressure"}) | {"value": 2.016, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 92} |  |
| 8 | `read_sensor`({"name": "valve_position"}) | {"value": 50.45, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 42} |  |
| 9 | `read_sensor`({"name": "feed_rate"}) | {"value": 1.002, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 79} |  |
| 10 | `read_sensor`({"name": "temp"}) | {"value": 180.06, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 83} | Everything stable. Let me continue monitoring at a reasonable cadence. |
| 11 | `read_sensor`({"name": "pressure"}) | {"value": 2.012, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 63} |  |
| 12 | `read_sensor`({"name": "temp_backup"}) | {"value": 179.43, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 97} |  |
| 13 | `get_alarms`({}) | {"value": [{"id": "A1", "code": "COOLANT_PUMP_TEMP", "raised_step": 6, "message": "Coolant pump motor temperature high"}], "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 65} |  |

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
