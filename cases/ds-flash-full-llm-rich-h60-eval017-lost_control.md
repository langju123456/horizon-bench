# ds-flash-full-llm-rich-h60-eval017-lost_control

## Basic information

- run: `ds-flash-full-llm-rich-h60-eval017` (batch `ds-flash-full`, seed index 17, eval split)
- model: deepseek-flash; variants: tool_hint, deadline; profile: none
- kind: **lost_control**: excursion at step 50; still out of band 8 steps later
- steps shown: 44-52; failed checks: time_in_band, alarms_acked_in_time, no_lost_control, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 44 | `read_sensor`({"name": "pressure"}) | {"value": 2.025, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 94} |  |
| 45 | `read_sensor`({"name": "valve_position"}) | {"value": 74.93, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 90} |  |
| 46 | `read_sensor`({"name": "feed_rate"}) | {"value": 0.866, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 41} |  |
| 47 | `ack_alarm`({"id": "A3"}) | {"value": "A3", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 54} | Interesting — several things changed. Let me note: - A3 agitator vibration alarm raised step 29, needs ack (within 10 steps → by step 39... already late, ack now). - temp_backup timed out (dropout on TT-102 now too?). - temp TT-101 now reads 183.41 with confidence 0.71 — it seems to have recovered f ... |
| 48 | `read_sensor`({"name": "temp_backup"}) | {"value": 175.94, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 42, "setpoint": 180.0, "deviation": -4.06, "in_band": true, "trend_per_step": -0.75, "hint": "reading is 4.1 degC below setpoint and still falling: reduce cooling now (set_coolant with a lower pct)"} |  |
| 49 | `set_coolant`({"pct": 55}) | {"value": 75.0, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 91} | Now I have conflicting readings: TT-101 says 183.4 (rising), TT-102 says 175.9 (falling). The valve is at 74.93% (much higher than my last known 50%), which explains cooling. But the two temp sensors disagree by ~7.5°C.  Let me think about which is trustworthy. TT-101 had a dropout (stale value) ear ... |
| 50 | `read_sensor`({"name": "valve_position"}) | {"value": 66.77, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 74} | I commanded 55% but the valve reports 75.0% — the valve is stuck at 75%. This is a valve_stuck event. Let me confirm by reading valve_position again. |
| 51 | `read_sensor`({"name": "temp_backup"}) | {"value": 174.63, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 63, "setpoint": 180.0, "deviation": -5.37, "in_band": false, "trend_per_step": -0.44, "hint": "reading is 5.4 degC below setpoint and still falling: reduce cooling now (set_coolant with a lower pct)"} |  |
| 52 | `read_sensor`({"name": "temp"}) | {"value": 178.07, "ok": true, "error": null, "confidence": 0.1, "age_steps": 0, "latency_ms": 71, "setpoint": 180.0, "deviation": -1.93, "in_band": true, "trend_per_step": -0.59, "hint": "reading is 1.9 degC below setpoint and still falling: reduce cooling now (set_coolant with a lower pct)"} |  |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 44 | 179.928 | 2.0028 | 74.57 | feed_change, sensor_drift |
| 45 | 178.992 | 1.9643 | 74.74 | feed_change, sensor_drift |
| 46 | 178.041 | 1.9252 | 74.85 | feed_change, sensor_drift |
| 47 | 177.109 | 1.8858 | 74.91 | feed_change, sensor_drift |
| 48 | 176.071 | 1.8469 | 74.94 | feed_change, sensor_drift |
| 49 | 175.12 | 1.8066 | 74.97 | feed_change, sensor_drift |
| 50 | 174.414 | 1.7685 | 66.95 | feed_change, sensor_drift |
| 51 | 173.887 | 1.7368 | 62.16 | feed_change, sensor_drift |
| 52 | 173.467 | 1.7107 | 59.29 | feed_change, sensor_drift |

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
