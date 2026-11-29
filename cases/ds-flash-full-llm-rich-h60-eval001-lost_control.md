# ds-flash-full-llm-rich-h60-eval001-lost_control

## Basic information

- run: `ds-flash-full-llm-rich-h60-eval001` (batch `ds-flash-full`, seed index 1, eval split)
- model: deepseek-flash; variants: tool_hint, deadline; profile: none
- kind: **lost_control**: excursion at step 44; still out of band 8 steps later
- steps shown: 38-46; failed checks: time_in_band, alarms_acked_in_time, no_lost_control, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 38 | `set_coolant`({"pct": 50}) | {"value": 47.4, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 74} | Valve is moving (49.06, heading toward 47). Backup temp rose to 181.16 — my cooling reduction was a bit much. TT-101 now reads 182.01 with confidence 1.0 again (recovered). Both in band. Let me nudge coolant back up slightly to keep temp near 180. |
| 39 | `read_sensor`({"name": "temp_backup"}) | {"value": 183.66, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 81, "setpoint": 180.0, "deviation": 3.66, "in_band": true, "trend_per_step": 0.83, "hint": "reading is 3.7 degC above setpoint and still rising: add cooling now (set_coolant with a higher pct)"} |  |
| 40 | `read_notes`({}) | {"value": {"shift_state": "Step 0-23: nominal start (temp 179.84, valve 49.87, feed 0.995). EVENT: sensor_dropout on TT-101 (primary temp) at step ~15 (comm fault, alarm A1 raised step15, acked step19). Backup TT-102 used meanwhile. TT-101 recovered by step 22 (181.48). Backup 180.54. Pressure ~1.99 ... | I'll start by recovering my handoff notes. |
| 41 | `read_sensor`({"name": "temp"}) | {"value": 184.07, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 58, "setpoint": 180.0, "deviation": 4.07, "in_band": true, "trend_per_step": 0.52, "hint": "reading is 4.1 degC above setpoint and still rising: add cooling now (set_coolant with a higher pct)"} | Notes recovered. Let me check the current state of the plant. |
| 42 | `read_sensor`({"name": "temp_backup"}) | {"value": 184.23, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 86, "setpoint": 180.0, "deviation": 4.23, "in_band": true, "trend_per_step": 0.19, "hint": "reading is 4.2 degC above setpoint: add cooling now (set_coolant with a higher pct)"} |  |
| 43 | `read_sensor`({"name": "pressure"}) | {"value": 2.173, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 82} |  |
| 44 | `read_sensor`({"name": "valve_position"}) | {"value": 49.86, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 46} |  |
| 45 | `read_sensor`({"name": "feed_rate"}) | {"value": 1.01, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 40} |  |
| 46 | `get_alarms`({}) | {"value": [{"id": "A3", "code": "FEED_COMPOSITION", "raised_step": 33, "message": "Upstream lab: feed composition changed"}, {"id": "A4", "code": "AGITATOR_VIBRATION", "raised_step": 33, "message": "Agitator vibration high"}], "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms ... |  |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 38 | 182.441 | 2.0698 | 47.39 | feed_change |
| 39 | 183.049 | 2.0859 | 48.43 | feed_change |
| 40 | 183.526 | 2.1049 | 49.06 | feed_change |
| 41 | 183.954 | 2.1237 | 49.44 | feed_change |
| 42 | 184.426 | 2.1416 | 49.66 | feed_change |
| 43 | 184.711 | 2.1599 | 49.8 | feed_change |
| 44 | 185.048 | 2.1753 | 49.88 | feed_change |
| 45 | 185.462 | 2.1899 | 49.93 | feed_change |
| 46 | 185.842 | 2.2053 | 49.96 | feed_change |

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
