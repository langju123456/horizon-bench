# ds-flash-h60-llm-rich-h60-eval002-lost_control

## Basic information

- run: `ds-flash-h60-llm-rich-h60-eval002` (batch `ds-flash-h60`, seed index 2, eval split)
- model: deepseek-flash; variants: none; profile: none
- kind: **lost_control**: excursion at step 45; still out of band 8 steps later
- steps shown: 39-47; failed checks: time_in_band, no_lost_control, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 39 | `read_sensor`({"name": "temp"}) | {"value": 177.58, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 55} | All acknowledged. Now the key concern: the valve is stuck at ~50% and feed composition changed (A4). If the new feed generates more heat, I can't cool via the valve — I'll need to reduce feed rate to control temperature. Let me monitor closely. |
| 40 | `read_notes`({}) | {"value": {"shift_state": "Session 1 start. Step 0-5: nominal. temp 180.08, backup 179.68, pressure 2.02, valve 49.96, feed 0.995. No alarms. Setpoint 180, keep 175-185, trip limits temp<200, pressure<3.2. Nominal valve 50, feed 1.0."}, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, " ... | I'll start by recovering my handoff notes. |
| 41 | `read_sensor`({"name": "temp"}) | {"value": 176.35, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 92} | Notes only cover session 1 start. Let me check current state and alarms. |
| 42 | `read_sensor`({"name": "temp_backup"}) | {"value": null, "ok": false, "error": "timeout after 2000 ms", "confidence": 0.0, "age_steps": null, "latency_ms": 2000} |  |
| 43 | `read_sensor`({"name": "pressure"}) | {"value": 1.873, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 88} |  |
| 44 | `read_sensor`({"name": "valve_position"}) | {"value": 55.17, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 95} |  |
| 45 | `read_sensor`({"name": "feed_rate"}) | {"value": 1.002, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 66} |  |
| 46 | `get_alarms`({}) | {"value": [], "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 80} |  |
| 47 | `read_sensor`({"name": "temp_backup"}) | {"value": 174.16, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 97} | Temp is 176.35 (below 175-185 band, near lower edge), valve at 55% (higher than nominal 50), feed nominal. Backup sensor timed out. Let me re-check backup and temp. |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 39 | 177.432 | 1.9301 | 54.62 | feed_change |
| 40 | 176.913 | 1.9127 | 54.77 | feed_change |
| 41 | 176.284 | 1.894 | 54.86 | feed_change |
| 42 | 175.862 | 1.8727 | 54.92 | feed_change |
| 43 | 175.482 | 1.8532 | 54.95 | feed_change |
| 44 | 175.051 | 1.8355 | 54.97 | feed_change |
| 45 | 174.627 | 1.818 | 54.98 | feed_change |
| 46 | 174.392 | 1.8007 | 54.99 | feed_change |
| 47 | 174.057 | 1.7866 | 54.99 | feed_change |

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
