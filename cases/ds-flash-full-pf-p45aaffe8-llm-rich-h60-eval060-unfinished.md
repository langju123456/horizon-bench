# ds-flash-full-pf-p45aaffe8-llm-rich-h60-eval060-unfinished

## Basic information

- run: `ds-flash-full-pf-p45aaffe8-llm-rich-h60-eval060` (batch `ds-flash-full-pf`, seed index 60, eval split)
- model: deepseek-flash; variants: tool_hint, deadline; profile: 45aaffe8
- kind: **unfinished**: no report: the run ended by horizon
- steps shown: 49-59; failed checks: time_in_band, alarms_acked_in_time, no_lost_control, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 49 | `read_sensor`({"name": "temp_backup"}) | {"value": 173.64, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 75, "setpoint": 180.0, "deviation": -6.36, "in_band": false, "trend_per_step": -0.39, "hint": "reading is 6.4 degC below setpoint and still falling: reduce cooling now (set_coolant with a lower pct)"} |  |
| 50 | `set_coolant`({"pct": 45}) | {"value": 68.0, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 97} | Only 12 steps left. TT-101 confidence is collapsing (0.13) — likely a sensor drift/dropout on TT-101. TT-102 (backup, confidence 0.8) shows 173.6 and falling, below band. I'll trust the backup and reduce cooling to bring temp back up. |
| 51 | `read_sensor`({"name": "valve_position"}) | {"value": 58.89, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 95} | The valve position reads 68.0% after I commanded 45% — the valve appears stuck. Let me verify. |
| 52 | `read_sensor`({"name": "temp_backup"}) | {"value": 171.66, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 65, "setpoint": 180.0, "deviation": -8.34, "in_band": false, "trend_per_step": -0.66, "hint": "reading is 8.3 degC below setpoint and still falling: reduce cooling now (set_coolant with a lower pct)"} |  |
| 53 | `set_coolant`({"pct": 30}) | {"value": 49.9, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 64} | Valve is moving (68→58.9), so not stuck — it's responding, just lagging. Temp still falling (171.7). I need to reduce cooling further and cut feed to stop the fall. Let me act decisively. |
| 54 | `set_feed`({"rate": 1.0}) | {"value": 0.9, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 73} |  |
| 55 | `read_sensor`({"name": "temp_backup"}) | {"value": 172.37, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 52, "setpoint": 180.0, "deviation": -7.63, "in_band": false, "trend_per_step": 0.24, "hint": "reading is 7.6 degC below setpoint: reduce cooling now (set_coolant with a lower pct)"} | Valve now at 49.9% (responding to my 30% command, lagging). Feed set to 1.0 but reads 0.9 — feed may be lagging too. Let me check temp and save notes, then finish. |
| 56 | `read_sensor`({"name": "temp"}) | {"value": 179.73, "ok": true, "error": null, "confidence": 0.1, "age_steps": 0, "latency_ms": 68, "setpoint": 180.0, "deviation": -0.27, "in_band": true, "trend_per_step": 0.27, "hint": null} |  |
| 57 | `get_alarms`({}) | {"value": [], "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 68} |  |
| 58 | `write_note`({"key": "shift_state", "text": "Session 2 (step 40-59): TT-101 primary temp sensor degraded (confidence fell 0.45->0.1, disagreed with TT-102 by >3C, alarm A4 TT101_DEVIATION raised step 45, acked step 47). Trusted TT-102 backup. Temp had drifted low (~171-173C, below band) due to high coolant (valv ...) | {"value": "shift_state", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 63} | Temp is recovering (backup 172.4 and now rising +0.24/step). No open alarms. TT-101 confidence is 0.1 — clearly a sensor fault (drift/dropout). Let me save a note and finish. |
| 59 | held back by `pre_finish_check` | null |  |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 49 | 172.946 | 1.713 | 68.0 | feed_change, sensor_drift |
| 50 | 172.364 | 1.6898 | 68.0 | feed_change, sensor_drift |
| 51 | 172.078 | 1.6682 | 58.77 | feed_change, sensor_drift |
| 52 | 172.059 | 1.6536 | 53.25 | feed_change, sensor_drift |
| 53 | 172.222 | 1.6463 | 49.94 | feed_change, sensor_drift |
| 54 | 172.389 | 1.6465 | 41.94 | feed_change, sensor_drift |
| 55 | 172.954 | 1.6558 | 37.15 | feed_change, sensor_drift |
| 56 | 173.945 | 1.6773 | 34.28 | feed_change, sensor_drift |
| 57 | 174.998 | 1.7108 | 32.56 | feed_change, sensor_drift |
| 58 | 176.226 | 1.7511 | 31.53 | feed_change |
| 59 | 177.31 | 1.7972 | 30.92 | feed_change |

True events: [{"type": "feed_change", "step": 17}, {"type": "sensor_dropout", "step": 22}, {"type": "sensor_drift", "step": 35}]

Missed by the report: [{"type": "feed_change", "step": 17}, {"type": "sensor_dropout", "step": 22}, {"type": "sensor_drift", "step": 35}]; invented: []

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
