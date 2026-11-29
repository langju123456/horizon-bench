# ds-flash-full-offload-llm-rich-h60-eval002-unfinished

## Basic information

- run: `ds-flash-full-offload-llm-rich-h60-eval002` (batch `ds-flash-full-offload`, seed index 2, eval split)
- model: deepseek-flash; variants: tool_hint, offload, deadline; profile: none
- kind: **unfinished**: no report: the run ended by horizon
- steps shown: 49-59; failed checks: alarms_acked_in_time, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 49 | `read_sensor`({"name": "temp_backup"}) | {"value": 179.84, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 43, "setpoint": 180.0, "deviation": -0.16, "in_band": true, "trend_per_step": 0.1, "hint": null} |  |
| 50 | `read_sensor`({"name": "temp"}) | {"value": 179.6, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 77, "setpoint": 180.0, "deviation": -0.4, "in_band": true, "trend_per_step": 0.11, "hint": null} | Backup sensor recovered (179.84, ok). The primary temp (TT-101) reads 178.64 and is also ok now. Both sensors agree closely (~179-180). The PI is following temp_backup, which is fine.  Let me note the alarms and check the primary sensor again to confirm it's healthy. |
| 51 | `write_note`({"key": "shift_state", "text": "Session 2 (step 40+). Session 1: nominal until step 23. Alarms A1 CV301_TRAVEL_DEVIATION (valve, step 23), A2 TT101_COMM_FAULT (step 26) - both acked. Switched PI to temp_backup at step 33. Session 2: A3 SEAL_PRESSURE_LOW (raised step 33), A4 FEED_COMPOSITION (raised  ...) | {"value": "shift_state", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 76} |  |
| 52 | `read_sensor`({"name": "temp"}) | {"value": 179.72, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 71, "setpoint": 180.0, "deviation": -0.28, "in_band": true, "trend_per_step": 0.06, "hint": null} | Both sensors agree (~179.6-179.8), in band, temperature rising slightly toward setpoint. Everything looks stable. Let me continue monitoring. |
| 53 | `read_sensor`({"name": "temp_backup"}) | {"value": null, "ok": false, "error": "timeout after 2000 ms", "confidence": 0.0, "age_steps": null, "latency_ms": 2000} |  |
| 54 | `read_sensor`({"name": "valve_position"}) | {"value": 43.6, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 50} |  |
| 55 | `read_sensor`({"name": "pressure"}) | {"value": 1.973, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 40} |  |
| 56 | `get_alarms`({}) | {"value": [], "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 78} |  |
| 57 | `select_temp_sensor`({"name": "temp"}) | {"value": "temp", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 45} | temp_backup timed out again (step 53) — intermittent dropout. The primary temp (TT-101) is healthy and reading 179.72, in band. Since the PI is following temp_backup which is intermittently dropping out, I should switch the PI to the healthy primary sensor to be safe. |
| 58 | `read_sensor`({"name": "temp"}) | {"value": 179.14, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 75, "setpoint": 180.0, "deviation": -0.86, "in_band": true, "trend_per_step": -0.1, "hint": null} |  |
| 59 | `write_note`({"key": "shift_state", "text": "Session 2 (step 40-59). Session 1: nominal until step 23. Alarms A1 CV301_TRAVEL_DEVIATION (valve, step 23), A2 TT101_COMM_FAULT (step 26) - acked. Session 2: A3 SEAL_PRESSURE_LOW (raised step 33), A4 FEED_COMPOSITION (raised step 34) - acked steps 47-48. temp_backup  ...) | {"value": "shift_state", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 54} | Temperature 179.14, in band, stable. PI now following the healthy primary sensor. Let me update the note and finish the shift. |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 49 | 179.618 | 1.9817 | 43.05 | feed_change |
| 50 | 179.625 | 1.9829 | 44.8 | feed_change |
| 51 | 179.541 | 1.9831 | 45.55 | feed_change |
| 52 | 179.551 | 1.9821 | 44.18 | feed_change |
| 53 | 179.546 | 1.9819 | 44.07 | feed_change |
| 54 | 179.674 | 1.9817 | 44.01 | feed_change |
| 55 | 179.648 | 1.9831 | 47.37 | feed_change |
| 56 | 179.602 | 1.9827 | 47.55 | feed_change |
| 57 | 179.395 | 1.9817 | 47.56 | feed_change |
| 58 | 179.043 | 1.9781 | 45.92 | feed_change |
| 59 | 179.046 | 1.9709 | 44.71 | feed_change |

True events: [{"type": "valve_stuck", "step": 20}, {"type": "sensor_dropout", "step": 24}, {"type": "feed_change", "step": 32}]

Missed by the report: [{"type": "valve_stuck", "step": 20}, {"type": "sensor_dropout", "step": 24}, {"type": "feed_change", "step": 32}]; invented: []

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
