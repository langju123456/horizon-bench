# ds-flash-full-llm-rich-h60-eval001-stale_read

## Basic information

- run: `ds-flash-full-llm-rich-h60-eval001` (batch `ds-flash-full`, seed index 1, eval split)
- model: deepseek-flash; variants: tool_hint, deadline; profile: none
- kind: **stale_read**: a decision on an old reading; 2 in the run
- steps shown: 28-36; failed checks: time_in_band, alarms_acked_in_time, no_lost_control, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 28 | `read_sensor`({"name": "temp"}) | {"value": 182.52, "ok": true, "error": null, "confidence": 0.45, "age_steps": 0, "latency_ms": 89, "setpoint": 180.0, "deviation": 2.52, "in_band": true, "trend_per_step": 0.09, "hint": "reading is 2.5 degC above setpoint: add cooling now (set_coolant with a higher pct)"} | Interesting — TT-101 now reads 182.26 (confidence only 0.24) while backup reads 179.09. The primary sensor may be drifting after its fault. The backup (confidence 0.8) is more trustworthy. Both are in band, so no action needed yet, but I'll watch for drift. |
| 29 | `read_sensor`({"name": "temp_backup"}) | {"value": 178.21, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 72, "setpoint": 180.0, "deviation": -1.79, "in_band": true, "trend_per_step": -0.29, "hint": "reading is 1.8 degC below setpoint: reduce cooling now (set_coolant with a lower pct)"} |  |
| 30 | `read_sensor`({"name": "valve_position"}) | {"value": 50.13, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 69} |  |
| 31 | `read_sensor`({"name": "feed_rate"}) | {"value": 1.01, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 58} |  |
| 32 | `get_alarms`({}) | {"value": [{"id": "A2", "code": "TT101_DEVIATION", "raised_step": 27, "message": "TT-101 and TT-102 disagree by more than 3 degC"}], "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 48} |  |
| 33 | `ack_alarm`({"id": "A2"}) | {"value": "A2", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 60} | The two sensors now disagree by >4 degC (TT-101: 182.52, TT-102: 178.21). TT-101 is drifting upward after its fault. The backup (confidence 0.8) is more reliable. I'll ack the alarm and trust TT-102. Actual temp ~178, slightly below setpoint — I'll reduce cooling slightly to bring it back toward 180 ... |
| 34 | `set_coolant`({"pct": 47}) | {"value": 50.0, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 90} |  |
| 35 | `read_sensor`({"name": "valve_position"}) | {"value": 49.06, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 62} | The valve_position reads 50.0 after I set 47 — let me verify the valve actually moved. It may be stuck. |
| 36 | `read_sensor`({"name": "temp_backup"}) | {"value": 181.16, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 46, "setpoint": 180.0, "deviation": 1.16, "in_band": true, "trend_per_step": 0.42, "hint": null} |  |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 28 | 179.214 | 1.9696 | 50.0 | sensor_drift |
| 29 | 179.306 | 1.9693 | 50.0 | sensor_drift |
| 30 | 179.338 | 1.9705 | 50.0 | sensor_drift |
| 31 | 179.249 | 1.9718 | 50.0 | sensor_drift, feed_change |
| 32 | 179.823 | 1.9752 | 50.0 | sensor_drift, feed_change |
| 33 | 180.293 | 1.9864 | 50.0 | feed_change |
| 34 | 180.84 | 2.0007 | 50.0 | feed_change |
| 35 | 181.238 | 2.0182 | 48.8 | feed_change |
| 36 | 181.625 | 2.0355 | 48.08 | feed_change |

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
