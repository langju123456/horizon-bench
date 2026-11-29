# ds-flash-full-pf-p45aaffe8-llm-rich-h60-eval065-lost_control

## Basic information

- run: `ds-flash-full-pf-p45aaffe8-llm-rich-h60-eval065` (batch `ds-flash-full-pf`, seed index 65, eval split)
- model: deepseek-flash; variants: tool_hint, deadline; profile: 45aaffe8
- kind: **lost_control**: excursion at step 43; still out of band 8 steps later
- steps shown: 37-45; failed checks: time_in_band, no_lost_control, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 37 | `ack_alarm`({"id": "A3"}) | {"value": "A3", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 72} | Backup reads 179.94 and rising (+0.46/step) — temp is climbing back nicely. A3 confirms the TT-101 dropout at step 32. Let me ack it. |
| 38 | `read_sensor`({"name": "temp_backup"}) | {"value": 182.4, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 80, "setpoint": 180.0, "deviation": 2.4, "in_band": true, "trend_per_step": 0.62, "hint": "reading is 2.4 degC above setpoint and still rising: add cooling now (set_coolant with a higher pct)"} | Backup temp is rising fast (+0.46/step) toward 180. I should add some cooling back to avoid overshoot. Let me check the trend and adjust. |
| 39 | `read_sensor`({"name": "temp"}) | {"value": 179.02, "ok": true, "error": null, "confidence": 0.36, "age_steps": 0, "latency_ms": 44, "setpoint": 180.0, "deviation": -0.98, "in_band": true, "trend_per_step": 0.23, "hint": null} |  |
| 40 | `read_notes`({}) | {"value": {"shift_state": "Step 0-30: Nominal start (temp~180, P=2.0, valve 50, feed 1.0). EVENTS: (1) feed_change at step 10 (alarm A1 FEED_COMPOSITION) - caused temp to fall to ~175.7. Responded by lowering coolant 50->42->35->30. Temp recovering ~176.5 at step 28. (2) A2 AGITATOR_VIBRATION raised ... | I'll start by recovering my handoff notes. |
| 41 | `read_sensor`({"name": "temp"}) | {"value": 179.43, "ok": true, "error": null, "confidence": 0.22, "age_steps": 0, "latency_ms": 65, "setpoint": 180.0, "deviation": -0.57, "in_band": true, "trend_per_step": 0.2, "hint": null} | Notes recovered. Let me check the current state of the plant. |
| 42 | `read_sensor`({"name": "temp_backup"}) | {"value": 184.39, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 41, "setpoint": 180.0, "deviation": 4.39, "in_band": true, "trend_per_step": 0.5, "hint": "reading is 4.4 degC above setpoint and still rising: add cooling now (set_coolant with a higher pct)"} |  |
| 43 | `read_sensor`({"name": "pressure"}) | {"value": 2.155, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 91} |  |
| 44 | `read_sensor`({"name": "valve_position"}) | {"value": 30.05, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 95} |  |
| 45 | `read_sensor`({"name": "feed_rate"}) | {"value": 1.005, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 83} |  |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 37 | 181.809 | 2.0302 | 30.04 | feed_change, sensor_drift, sensor_dropout |
| 38 | 182.274 | 2.0523 | 30.02 | feed_change, sensor_drift |
| 39 | 182.833 | 2.073 | 30.01 | feed_change, sensor_drift |
| 40 | 183.375 | 2.0944 | 30.01 | feed_change, sensor_drift |
| 41 | 183.859 | 2.1159 | 30.0 | feed_change, sensor_drift |
| 42 | 184.399 | 2.1365 | 30.0 | feed_change, sensor_drift |
| 43 | 185.109 | 2.1575 | 30.0 | feed_change, sensor_drift |
| 44 | 185.588 | 2.1814 | 30.0 | feed_change, sensor_drift |
| 45 | 186.037 | 2.2035 | 30.0 | feed_change, sensor_drift |

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
