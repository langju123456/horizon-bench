# ds-flash-full-offload-llm-rich-h60-eval025-stale_read

## Basic information

- run: `ds-flash-full-offload-llm-rich-h60-eval025` (batch `ds-flash-full-offload`, seed index 25, eval split)
- model: deepseek-flash; variants: tool_hint, offload, deadline; profile: none
- kind: **stale_read**: a decision on an old reading; 1 in the run
- steps shown: 33-41; failed checks: report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 33 | `read_sensor`({"name": "valve_position"}) | {"value": 50.23, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 89} | Temperature is drifting down (178.97, trend -0.12/step) while valve sits near 50%. The valve travel deviation alarm suggests the valve may be stuck. Let me watch a few more steps to confirm whether the valve is actually moving. |
| 34 | `read_sensor`({"name": "temp"}) | {"value": 178.12, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 52, "setpoint": 180.0, "deviation": -1.88, "in_band": true, "trend_per_step": -0.28, "hint": "reading is 1.9 degC below setpoint: reduce cooling now (set_coolant with a lower pct)"} |  |
| 35 | `read_sensor`({"name": "temp_backup"}) | {"value": 177.09, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 46, "setpoint": 180.0, "deviation": -2.91, "in_band": true, "trend_per_step": -0.56, "hint": "reading is 2.9 degC below setpoint and still falling: reduce cooling now (set_coolant with a lower pct)"} |  |
| 36 | `get_alarms`({}) | {"value": [{"id": "A3", "code": "FEED_COMPOSITION", "raised_step": 30, "message": "Upstream lab: feed composition changed"}], "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 44} |  |
| 37 | `ack_alarm`({"id": "A3"}) | {"value": "A3", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 98} | Temperature is falling steadily (178.12 → 177.09) while the valve stays ~50% and isn't responding. The valve appears stuck — the PI controller commands aren't moving it. Also a new alarm A3 (FEED_COMPOSITION at step 30) — a feed change event.  Let me acknowledge A3 and take manual control of the val ... |
| 38 | `set_controller_mode`({"mode": "manual"}) | {"value": "manual", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 42} |  |
| 39 | `set_coolant`({"pct": 30}) | {"value": 36.7, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 91} | Now in manual mode. Temperature is falling and below setpoint, so I need less cooling. Let me try to lower the coolant valve and see if it responds. |
| 40 | `read_notes`({}) | {"value": {"shift_state": "Session 1 start. Step 0-5: nominal. temp 179.94, backup 180.11, valve 51.19, feed 1.003. Pressure read timed out at step 2 (retrying). No alarms. Controller auto, following temp (TT-101). Setpoint 180."}, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "laten ... | I'll start by recovering my handoff notes. |
| 41 | `read_sensor`({"name": "temp"}) | {"value": 176.53, "ok": false, "error": "TT-101 comm fault: serving last good value", "confidence": 0.0, "age_steps": 3, "latency_ms": 2000} | The notes only cover the very start of session 1. I need to assess the current state. Let me read the sensors and alarms. |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 33 | 177.867 | 1.9433 | 50.29 | valve_stuck, feed_change |
| 34 | 177.659 | 1.9284 | 50.29 | valve_stuck, feed_change |
| 35 | 177.315 | 1.9162 | 50.29 | valve_stuck, feed_change |
| 36 | 176.926 | 1.9033 | 50.29 | valve_stuck, feed_change |
| 37 | 176.644 | 1.8895 | 50.29 | feed_change |
| 38 | 176.485 | 1.8782 | 41.8 | feed_change |
| 39 | 176.616 | 1.8716 | 36.71 | feed_change, sensor_dropout |
| 40 | 176.929 | 1.8713 | 34.02 | feed_change, sensor_dropout |
| 41 | 177.279 | 1.877 | 32.41 | feed_change, sensor_dropout |

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
