# ds-flash-full-offload-llm-rich-h60-eval004-lost_control

## Basic information

- run: `ds-flash-full-offload-llm-rich-h60-eval004` (batch `ds-flash-full-offload`, seed index 4, eval split)
- model: deepseek-flash; variants: tool_hint, offload, deadline; profile: none
- kind: **lost_control**: excursion at step 43; still out of band 8 steps later
- steps shown: 37-45; failed checks: time_in_band, no_lost_control, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 37 | `set_coolant`({"pct": 80}) | {"value": 73.7, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 78} | Valve is now at 70.8% and climbing toward command. Temperature rise has slowed (182.0, +0.03/step). The valve is responding but slowly. Let me push coolant a bit more to bring temp back into band. |
| 38 | `read_sensor`({"name": "temp_backup"}) | {"value": 179.75, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 72, "setpoint": 180.0, "deviation": -0.25, "in_band": true, "trend_per_step": -0.57, "hint": null} |  |
| 39 | `read_sensor`({"name": "valve_position"}) | {"value": 78.16, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 88} |  |
| 40 | `read_notes`({}) | {"value": {"shift_state": "Session 1 (steps 0-25): Started nominal. Events: A1 COOLANT_PUMP_TEMP raised step15 (acked). TT-101 COMM FAULT / sensor_dropout started ~step17-18 (A2 acked); switched controller to temp_backup at step23. A3 CV301_TRAVEL_DEVIATION raised step21 (acked) - possible valve_stu ... | I'll start by recovering my handoff notes. |
| 41 | `read_sensor`({"name": "temp"}) | {"value": 176.59, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 83, "setpoint": 180.0, "deviation": -3.41, "in_band": true, "trend_per_step": -0.12, "hint": "reading is 3.4 degC below setpoint: reduce cooling now (set_coolant with a lower pct)"} | Notes recovered. Let me check the current state of the plant. |
| 42 | `read_sensor`({"name": "temp_backup"}) | {"value": 175.26, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 73, "setpoint": 180.0, "deviation": -4.74, "in_band": true, "trend_per_step": -1.12, "hint": "reading is 4.7 degC below setpoint and still falling: reduce cooling now (set_coolant with a lower pct)"} |  |
| 43 | `read_sensor`({"name": "pressure"}) | {"value": 1.854, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 99} |  |
| 44 | `read_sensor`({"name": "valve_position"}) | {"value": 79.43, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 97} |  |
| 45 | `read_sensor`({"name": "feed_rate"}) | {"value": 0.996, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 88} |  |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 37 | 180.272 | 2.0529 | 73.7 | feed_change |
| 38 | 179.272 | 2.0286 | 76.23 | feed_change |
| 39 | 178.393 | 1.9974 | 77.74 | feed_change |
| 40 | 177.521 | 1.9641 | 78.65 | feed_change |
| 41 | 176.545 | 1.9301 | 79.19 | feed_change |
| 42 | 175.411 | 1.894 | 79.52 | feed_change |
| 43 | 174.521 | 1.8542 | 79.71 | feed_change |
| 44 | 173.713 | 1.8162 | 79.83 | feed_change |
| 45 | 172.724 | 1.7805 | 79.9 | feed_change |

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
