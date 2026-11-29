# ds-flash-full-llm-rich-h60-eval002-lost_control

## Basic information

- run: `ds-flash-full-llm-rich-h60-eval002` (batch `ds-flash-full`, seed index 2, eval split)
- model: deepseek-flash; variants: tool_hint, deadline; profile: none
- kind: **lost_control**: excursion at step 45; still out of band 8 steps later
- steps shown: 39-47; failed checks: time_in_band, alarms_acked_in_time, no_lost_control, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 39 | `ack_alarm`({"id": "A3"}) | {"value": "A3", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 55} | The valve IS following (51.7, moving toward 55) — so the earlier A1 was transient. But now temp_backup dropped to 178.07 and falling (trend -0.27) — my extra cooling is overshooting. Also two new alarms: A3 (seal pressure low) and A4 (feed composition changed). Let me ack them and back off the coola ... |
| 40 | `read_notes`({}) | {"value": {"shift_state": "Step 0-5: All nominal. temp=180.08, backup=179.68, pressure=2.02, valve=49.96%, feed=0.995. No alarms. Setpoint 180. Watch for disturbances."}, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 85} | I'll start by recovering my handoff notes. |
| 41 | `read_sensor`({"name": "temp"}) | {"value": 176.55, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 92, "setpoint": 180.0, "deviation": -3.45, "in_band": true, "trend_per_step": -0.18, "hint": "reading is 3.5 degC below setpoint: reduce cooling now (set_coolant with a lower pct)"} | Notes only cover steps 0-5. Let me check the current state of the plant. |
| 42 | `read_sensor`({"name": "temp_backup"}) | {"value": null, "ok": false, "error": "timeout after 2000 ms", "confidence": 0.0, "age_steps": null, "latency_ms": 2000} |  |
| 43 | `read_sensor`({"name": "pressure"}) | {"value": 1.88, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 88} |  |
| 44 | `read_sensor`({"name": "valve_position"}) | {"value": 55.15, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 95} |  |
| 45 | `read_sensor`({"name": "feed_rate"}) | {"value": 1.002, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 66} |  |
| 46 | `get_alarms`({}) | {"value": [{"id": "A4", "code": "FEED_COMPOSITION", "raised_step": 34, "message": "Upstream lab: feed composition changed"}], "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 80} |  |
| 47 | `ack_alarm`({"id": "A4"}) | {"value": "A4", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 97} | Temp is 176.55 and trending down (-0.18/step), valve at 55% (higher than nominal 50%). Backup sensor timed out. There's an unacked alarm A4 (feed composition change at step 34). Let me ack it and reduce cooling. |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 39 | 177.616 | 1.9357 | 54.36 | feed_change |
| 40 | 177.104 | 1.9191 | 54.62 | feed_change |
| 41 | 176.478 | 1.9009 | 54.77 | feed_change |
| 42 | 176.056 | 1.88 | 54.86 | feed_change |
| 43 | 175.677 | 1.8607 | 54.92 | feed_change |
| 44 | 175.245 | 1.8431 | 54.95 | feed_change |
| 45 | 174.82 | 1.8256 | 54.97 | feed_change |
| 46 | 174.583 | 1.8084 | 54.98 | feed_change |
| 47 | 174.246 | 1.7943 | 54.99 | feed_change |

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
