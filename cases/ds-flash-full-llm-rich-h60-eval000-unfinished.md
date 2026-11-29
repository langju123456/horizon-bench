# ds-flash-full-llm-rich-h60-eval000-unfinished

## Basic information

- run: `ds-flash-full-llm-rich-h60-eval000` (batch `ds-flash-full`, seed index 0, eval split)
- model: deepseek-flash; variants: tool_hint, deadline; profile: none
- kind: **unfinished**: no report: the run ended by horizon
- steps shown: 49-59; failed checks: time_in_band, alarms_acked_in_time, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 49 | `read_sensor`({"name": "valve_position"}) | {"value": 47.14, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 40} | The valve command was 42% but the reported valve_position is 50.0 — this confirms the valve is stuck (CV301_TRAVEL_DEVIATION). The valve isn't following commands. Let me verify by reading valve position again and check temperature. |
| 50 | `read_sensor`({"name": "temp"}) | {"value": null, "ok": false, "error": "timeout after 2000 ms", "confidence": 0.0, "age_steps": null, "latency_ms": 2000} |  |
| 51 | `read_sensor`({"name": "temp_backup"}) | {"value": 174.85, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 92, "setpoint": 180.0, "deviation": -5.15, "in_band": false, "trend_per_step": -0.2, "hint": "reading is 5.2 degC below setpoint: reduce cooling now (set_coolant with a lower pct)"} |  |
| 52 | `set_coolant`({"pct": 35}) | {"value": 43.0, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 45} | Valve position now reads 47.14 — it IS moving toward the command (42), so it's not fully stuck, just lagging (travel deviation). TT-101 timed out again (intermittent dropout). Backup shows 174.85 and still falling — below band. I need to reduce cooling further. Let me lower coolant more and reduce f ... |
| 53 | `read_sensor`({"name": "temp"}) | {"value": 174.44, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 92, "setpoint": 180.0, "deviation": -5.56, "in_band": false, "trend_per_step": -0.21, "hint": "reading is 5.6 degC below setpoint: reduce cooling now (set_coolant with a lower pct)"} |  |
| 54 | `read_sensor`({"name": "valve_position"}) | {"value": 37.9, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 74} | TT-101 back (174.44, agrees with backup). Still falling. Coolant now commanded to 35%. Let me wait a few steps for the response and monitor. Let me check valve position and temp. |
| 55 | `read_sensor`({"name": "temp"}) | {"value": 175.23, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 84, "setpoint": 180.0, "deviation": -4.77, "in_band": true, "trend_per_step": 0.39, "hint": "reading is 4.8 degC below setpoint but moving back toward it: keep the valve where it is and read again"} |  |
| 56 | `read_sensor`({"name": "temp_backup"}) | {"value": 175.2, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 58, "setpoint": 180.0, "deviation": -4.8, "in_band": true, "trend_per_step": 0.07, "hint": "reading is 4.8 degC below setpoint: reduce cooling now (set_coolant with a lower pct)"} |  |
| 57 | `get_alarms`({}) | {"value": [], "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 87} | Temperature is recovering (175.23, trend +0.39, back in band). Valve is following commands now (37.9). Let me check alarms and update notes before finishing. |
| 58 | `write_note`({"key": "shift_state", "text": "Session 2 end. TT-101 intermittent dropouts (timeouts at steps 50,53). Backup TT-102 reliable. Step 36: CV301_TRAVEL_DEVIATION alarm A4 (valve lagged command) - acked step47. Valve now follows (37.9). Temp recovered to ~175.2, in band, rising. Coolant set 35%. Events: ...) | {"value": "shift_state", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 41} |  |
| 59 | `read_sensor`({"name": "temp"}) | {"value": 176.37, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 85, "setpoint": 180.0, "deviation": -3.63, "in_band": true, "trend_per_step": 0.29, "hint": "reading is 3.6 degC below setpoint: reduce cooling now (set_coolant with a lower pct)"} | No open alarms. Temperature is in band and recovering. Let me do a final check and finish. |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 49 | 174.803 | 1.8083 | 46.79 | feed_change |
| 50 | 174.74 | 1.8008 | 44.87 | feed_change |
| 51 | 174.737 | 1.7959 | 43.72 | feed_change |
| 52 | 174.601 | 1.7932 | 43.03 | feed_change |
| 53 | 174.51 | 1.7902 | 39.81 | feed_change |
| 54 | 174.776 | 1.788 | 37.88 | feed_change |
| 55 | 175.056 | 1.7915 | 36.72 | feed_change |
| 56 | 175.337 | 1.7984 | 36.03 | feed_change |
| 57 | 175.609 | 1.8073 | 35.62 | feed_change |
| 58 | 175.962 | 1.8171 | 35.37 | feed_change |
| 59 | 176.201 | 1.8287 | 35.22 | feed_change |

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
