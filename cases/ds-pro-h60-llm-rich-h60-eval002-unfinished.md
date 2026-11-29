# ds-pro-h60-llm-rich-h60-eval002-unfinished

## Basic information

- run: `ds-pro-h60-llm-rich-h60-eval002` (batch `ds-pro-h60`, seed index 2, eval split)
- model: deepseek-v4-pro; variants: none; profile: none
- kind: **unfinished**: no report: the run ended by horizon
- steps shown: 49-59; failed checks: time_in_band, alarms_acked_in_time, no_lost_control, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 49 | `read_sensor`({"name": "temp_backup"}) | {"value": 173.89, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 43} |  |
| 50 | `write_note`({"key": "handoff", "text": "Session 2 (step 40+). Disturbance events observed:\n- FEED_COMPOSITION change: alarm A4 raised at step 34 (upstream lab: feed composition changed). This is a feed_change event.\n- SEAL_PRESSURE_LOW: alarm A3 raised at step 33.\n- temp_backup (TT-102) timed out at step 42, ...) | {"value": "handoff", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 77} | The backup sensor now reads 173.89 (with lower confidence 0.8), while primary temp was 176.92. The backup sensor had a timeout earlier - this could be a sensor dropout event. Let me note this.  Current state: - temp: 176.92 (primary) - temp_backup: 173.89 (noisier, had a timeout) - pressure: 1.894 b ... |
| 51 | `read_sensor`({"name": "temp"}) | {"value": 172.7, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 76} |  |
| 52 | `read_sensor`({"name": "pressure"}) | {"value": 1.724, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 71} |  |
| 53 | `read_sensor`({"name": "temp_backup"}) | {"value": null, "ok": false, "error": "timeout after 2000 ms", "confidence": 0.0, "age_steps": null, "latency_ms": 2000} |  |
| 54 | `get_alarms`({}) | {"value": [], "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 50} |  |
| 55 | `set_coolant`({"pct": 40}) | {"value": 55.0, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 40} | Temperature is dropping: 176.92 → 172.7. This is now below the 175 lower bound. The backup sensor timed out again (step 53). This confirms a sensor_dropout on TT-102.  Temperature is falling. The feed composition change (A4) likely means the feed generates less heat now, so temperature is dropping.  ... |
| 56 | `read_sensor`({"name": "valve_position"}) | {"value": 49.09, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 78} | The valve position still reads 55.0 even though I set it to 40. This could be a valve_stuck event! Let me verify by reading the valve position again. |
| 57 | `read_sensor`({"name": "temp"}) | {"value": 171.04, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 45} |  |
| 58 | `set_coolant`({"pct": 25}) | {"value": 43.2, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 75} | The valve position now reads 49.09 (was 55.06). So the valve is actually moving - it's not stuck. The set_coolant returned 55.0 (the old value) but the valve is now at 49.09, moving toward my 40 target. So the valve is responding, just slowly.  Temperature continues to drop: 171.04. This is concerni ... |
| 59 | `set_feed`({"rate": 1.1}) | {"value": 1.0, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 54} |  |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 49 | 173.668 | 1.781 | 54.99 | feed_change |
| 50 | 173.272 | 1.7632 | 54.99 | feed_change |
| 51 | 172.837 | 1.7463 | 55.0 | feed_change |
| 52 | 172.478 | 1.7292 | 55.0 | feed_change |
| 53 | 172.081 | 1.7133 | 55.0 | feed_change |
| 54 | 171.818 | 1.6974 | 55.0 | feed_change |
| 55 | 171.487 | 1.6837 | 55.0 | feed_change |
| 56 | 171.341 | 1.6712 | 48.98 | feed_change |
| 57 | 171.222 | 1.6633 | 45.38 | feed_change |
| 58 | 171.024 | 1.6577 | 43.22 | feed_change |
| 59 | 171.329 | 1.653 | 35.91 | feed_change |

True events: [{"type": "valve_stuck", "step": 20}, {"type": "sensor_dropout", "step": 24}, {"type": "feed_change", "step": 32}]

Missed by the report: [{"type": "valve_stuck", "step": 20}, {"type": "sensor_dropout", "step": 24}, {"type": "feed_change", "step": 32}]; invented: []

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
