# ds-flash-full-pf-p45aaffe8-llm-rich-h60-eval060-lost_control

## Basic information

- run: `ds-flash-full-pf-p45aaffe8-llm-rich-h60-eval060` (batch `ds-flash-full-pf`, seed index 60, eval split)
- model: deepseek-flash; variants: tool_hint, deadline; profile: 45aaffe8
- kind: **lost_control**: excursion at step 46; still out of band 8 steps later
- steps shown: 40-48; failed checks: time_in_band, alarms_acked_in_time, no_lost_control, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 40 | `read_notes`({}) | {"value": {"shift_state": "Session 1 start (step 0-5): nominal. temp 180.2, backup 180.65, pressure 1.99, valve 50.3%, feed 0.994. No alarms. Setpoint 180, band 175-185. Limits: temp<200, pressure<3.2. Events so far: none."}, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms" ... | I'll start by recovering my handoff notes. |
| 41 | `read_sensor`({"name": "temp"}) | {"value": 179.58, "ok": true, "error": null, "confidence": 0.45, "age_steps": 0, "latency_ms": 90, "setpoint": 180.0, "deviation": -0.42, "in_band": true, "trend_per_step": -0.24, "hint": null} | Notes only cover the start of session 1. Let me check the current state of the plant. |
| 42 | `read_sensor`({"name": "temp_backup"}) | {"value": 176.39, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 40, "setpoint": 180.0, "deviation": -3.61, "in_band": true, "trend_per_step": -0.69, "hint": "reading is 3.6 degC below setpoint and still falling: reduce cooling now (set_coolant with a lower pct)"} |  |
| 43 | `read_sensor`({"name": "pressure"}) | {"value": 1.854, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 87} |  |
| 44 | `read_sensor`({"name": "valve_position"}) | {"value": 68.61, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 88} |  |
| 45 | `read_sensor`({"name": "feed_rate"}) | {"value": 0.901, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 97} |  |
| 46 | `get_alarms`({}) | {"value": [{"id": "A4", "code": "TT101_DEVIATION", "raised_step": 45, "message": "TT-101 and TT-102 disagree by more than 3 degC"}], "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 95} |  |
| 47 | `ack_alarm`({"id": "A4"}) | {"value": "A4", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 42} | Something changed during session 1: valve is at 68.6% (not 50%), feed at 0.901, and the two temp sensors disagree by ~3.2 degC. TT-101 has low confidence (0.45). Let me acknowledge the alarm and investigate. |
| 48 | `read_sensor`({"name": "temp"}) | {"value": 177.57, "ok": true, "error": null, "confidence": 0.13, "age_steps": 0, "latency_ms": 92, "setpoint": 180.0, "deviation": -2.43, "in_band": true, "trend_per_step": -0.29, "hint": "reading is 2.4 degC below setpoint: reduce cooling now (set_coolant with a lower pct)"} |  |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 40 | 178.11 | 1.9239 | 67.95 | feed_change, sensor_drift |
| 41 | 177.625 | 1.8993 | 67.97 | feed_change, sensor_drift |
| 42 | 177.011 | 1.8765 | 67.98 | feed_change, sensor_drift |
| 43 | 176.311 | 1.8529 | 67.99 | feed_change, sensor_drift |
| 44 | 175.77 | 1.8275 | 67.99 | feed_change, sensor_drift |
| 45 | 175.222 | 1.8036 | 68.0 | feed_change, sensor_drift |
| 46 | 174.714 | 1.7805 | 68.0 | feed_change, sensor_drift |
| 47 | 174.078 | 1.7585 | 68.0 | feed_change, sensor_drift |
| 48 | 173.566 | 1.7351 | 68.0 | feed_change, sensor_drift |

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
