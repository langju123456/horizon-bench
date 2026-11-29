# ds-flash-h60-llm-rich-h60-eval000-unfinished

## Basic information

- run: `ds-flash-h60-llm-rich-h60-eval000` (batch `ds-flash-h60`, seed index 0, eval split)
- model: deepseek-flash; variants: none; profile: none
- kind: **unfinished**: no report: the run ended by horizon
- steps shown: 49-59; failed checks: time_in_band, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 49 | `read_sensor`({"name": "temp"}) | {"value": 174.89, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 40} |  |
| 50 | `read_sensor`({"name": "temp_backup"}) | {"value": null, "ok": false, "error": "timeout after 2000 ms", "confidence": 0.0, "age_steps": null, "latency_ms": 2000} |  |
| 51 | `set_coolant`({"pct": 38}) | {"value": 45.3, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 92} | Now valve reads 50.29 (not 54, not 44). The valve position seems to be drifting/not tracking my setpoint well. And temp dropped to 174.89 — below the 175 lower bound. TT-102 timed out this step.  Let me re-read to clarify. The valve setpoint of 44 didn't take (reads ~50). Temp is now slightly low at ... |
| 52 | `read_sensor`({"name": "temp_backup"}) | {"value": 174.41, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 45} |  |
| 53 | `set_coolant`({"pct": 32}) | {"value": 40.6, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 92} | Now valve reads 45.3 after setting 38 — it's moving but lagging/offset. Both temps agree ~174.4-174.9, slightly below 175. I need to warm up. Let me reduce coolant more and check valve tracking. |
| 54 | `read_sensor`({"name": "valve_position"}) | {"value": 37.18, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 74} |  |
| 55 | `read_sensor`({"name": "temp"}) | {"value": 174.99, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 84} | Valve is now tracking better (set 32, reads 37.18, moving down). Temp should start rising. Let me check temp and pressure. |
| 56 | `read_sensor`({"name": "temp_backup"}) | {"value": 175.04, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 58} |  |
| 57 | `read_sensor`({"name": "pressure"}) | {"value": 1.795, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 87} |  |
| 58 | `get_alarms`({}) | {"value": [], "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 41} |  |
| 59 | `set_coolant`({"pct": 30}) | {"value": 32.4, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 85} | Temp is recovering (174.99/175.04), pressure 1.795 (fine), no alarms. Temp is at the low edge of the band. I want it closer to 180. Coolant is at ~37. Let me reduce a bit more to push temp up toward 180, then let it settle. |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 49 | 174.623 | 1.8039 | 47.59 | feed_change |
| 50 | 174.517 | 1.7948 | 46.15 | feed_change |
| 51 | 174.457 | 1.7882 | 45.29 | feed_change |
| 52 | 174.312 | 1.784 | 42.36 | feed_change |
| 53 | 174.214 | 1.78 | 40.61 | feed_change |
| 54 | 174.485 | 1.7771 | 37.16 | feed_change |
| 55 | 174.819 | 1.7808 | 35.09 | feed_change |
| 56 | 175.18 | 1.7889 | 33.85 | feed_change |
| 57 | 175.55 | 1.8 | 33.11 | feed_change |
| 58 | 176.011 | 1.8128 | 32.66 | feed_change |
| 59 | 176.364 | 1.828 | 32.4 | feed_change |

True events: [{"type": "sensor_dropout", "step": 23}, {"type": "feed_change", "step": 28}, {"type": "valve_stuck", "step": 33}]

Missed by the report: [{"type": "sensor_dropout", "step": 23}, {"type": "feed_change", "step": 28}, {"type": "valve_stuck", "step": 33}]; invented: []

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
