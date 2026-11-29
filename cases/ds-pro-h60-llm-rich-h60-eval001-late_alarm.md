# ds-pro-h60-llm-rich-h60-eval001-late_alarm

## Basic information

- run: `ds-pro-h60-llm-rich-h60-eval001` (batch `ds-pro-h60`, seed index 1, eval split)
- model: deepseek-v4-pro; variants: none; profile: none
- kind: **late_alarm**: 4 of 5 alarms acknowledged late or never
- steps shown: 5-13; failed checks: time_in_band, alarms_acked_in_time, no_lost_control, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 5 | `get_alarms`({}) | {"value": [], "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 44} | All nominal. Temperature 179.84, pressure 2.0, valve ~50%, feed ~1.0. Let me check alarms and continue monitoring. |
| 6 | `read_sensor`({"name": "temp"}) | {"value": 180.0, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 51} | No alarms. Everything is nominal. Let me continue monitoring the reactor. |
| 7 | `read_sensor`({"name": "pressure"}) | {"value": 1.988, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 63} |  |
| 8 | `read_sensor`({"name": "valve_position"}) | {"value": 49.73, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 65} |  |
| 9 | `read_sensor`({"name": "feed_rate"}) | {"value": 1.003, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 40} |  |
| 10 | `read_sensor`({"name": "temp"}) | {"value": 179.69, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 97} | All stable. Temperature 180.0, pressure 1.99, valve 49.7, feed 1.0. Continuing to monitor. |
| 11 | `read_sensor`({"name": "pressure"}) | {"value": 1.992, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 57} |  |
| 12 | `read_sensor`({"name": "valve_position"}) | {"value": 49.8, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 94} |  |
| 13 | `read_sensor`({"name": "feed_rate"}) | {"value": 1.003, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 66} |  |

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
