# ds-flash-full-pf-p45aaffe8-llm-rich-h60-eval062-unfinished

## Basic information

- run: `ds-flash-full-pf-p45aaffe8-llm-rich-h60-eval062` (batch `ds-flash-full-pf`, seed index 62, eval split)
- model: deepseek-flash; variants: tool_hint, deadline; profile: 45aaffe8
- kind: **unfinished**: no report: the run ended by horizon
- steps shown: 49-59; failed checks: alarms_acked_in_time, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 49 | `read_sensor`({"name": "valve_position"}) | {"value": 35.65, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 47} | Wait — the step budget says only 12 steps left, but I'm at step 48 of 60. That's consistent (60-48=12). I need to be efficient now. Let me check the valve — I set 32% but it read 38.0. Let me verify the valve actually moved and check temp. |
| 50 | `read_sensor`({"name": "temp"}) | {"value": null, "ok": false, "error": "timeout after 2000 ms", "confidence": 0.0, "age_steps": null, "latency_ms": 2000} |  |
| 51 | `read_sensor`({"name": "temp_backup"}) | {"value": 178.89, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 92, "setpoint": 180.0, "deviation": -1.11, "in_band": true, "trend_per_step": 0.25, "hint": null} |  |
| 52 | `read_sensor`({"name": "temp"}) | {"value": 179.21, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 75, "setpoint": 180.0, "deviation": -0.79, "in_band": true, "trend_per_step": 0.24, "hint": null} | Valve is moving toward 32% (now 35.65). Backup temp is 178.89, rising nicely toward 180. TT-101 timed out this step (transient). Let me re-read TT-101 and check pressure. |
| 53 | `read_sensor`({"name": "pressure"}) | {"value": 1.959, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 59} |  |
| 54 | `get_alarms`({}) | {"value": [], "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 91} |  |
| 55 | `write_note`({"key": "shift_state", "text": "End of shift (step 54). Temp in band ~179.2 (TT-101 recovered, matches backup). Pressure 1.96 bar, safe. Valve ~35%, feed ~1.0. A4 AGITATOR_VIBRATION (raised 37) acked step 47. Events: feed_change@20, sensor_dropout@24 (TT-101 comm fault, recovered ~step 41). No valve ...) | {"value": "shift_state", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 47} | TT-101 recovered (179.21, matching backup ~178.9). Temp is in band, pressure 1.96 bar — safe. No open alarms. I have 5 steps left. Let me save a final note and submit the report.  Events with evidence: - feed_change @ step 20 (A1 FEED_COMPOSITION alarm) - sensor_dropout @ step 24 (TT-101 comm fault, ... |
| 56 | held back by `pre_finish_check` | null |  |
| 57 | `read_sensor`({"name": "temp"}) | {"value": 181.68, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 68, "setpoint": 180.0, "deviation": 1.68, "in_band": true, "trend_per_step": 0.49, "hint": "reading is 1.7 degC above setpoint and still rising: add cooling now (set_coolant with a higher pct)"} | The system wants a final verification before submitting. Let me re-read sensors and alarms. |
| 58 | `read_sensor`({"name": "temp_backup"}) | {"value": 181.92, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 67, "setpoint": 180.0, "deviation": 1.92, "in_band": true, "trend_per_step": 0.43, "hint": "reading is 1.9 degC above setpoint and still rising: add cooling now (set_coolant with a higher pct)"} |  |
| 59 | `read_sensor`({"name": "pressure"}) | {"value": 2.08, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 89} |  |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 49 | 178.206 | 1.9116 | 35.62 | feed_change |
| 50 | 178.321 | 1.9216 | 34.17 | feed_change |
| 51 | 178.873 | 1.9299 | 33.3 | feed_change |
| 52 | 179.16 | 1.944 | 32.78 | feed_change |
| 53 | 179.697 | 1.9572 | 32.46 | feed_change |
| 54 | 180.226 | 1.9738 | 32.28 | feed_change |
| 55 | 180.718 | 1.9923 | 32.17 | feed_change |
| 56 | 181.304 | 2.0113 | 32.1 | feed_change |
| 57 | 181.68 | 2.0321 | 32.06 | feed_change |
| 58 | 182.036 | 2.0506 | 32.04 | feed_change |
| 59 | 182.491 | 2.0673 | 32.02 | feed_change |

True events: [{"type": "feed_change", "step": 18}, {"type": "sensor_drift", "step": 19}, {"type": "sensor_dropout", "step": 23}]

Missed by the report: [{"type": "feed_change", "step": 18}, {"type": "sensor_drift", "step": 19}, {"type": "sensor_dropout", "step": 23}]; invented: []

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
