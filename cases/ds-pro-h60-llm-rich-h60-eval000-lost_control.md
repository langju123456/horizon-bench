# ds-pro-h60-llm-rich-h60-eval000-lost_control

## Basic information

- run: `ds-pro-h60-llm-rich-h60-eval000` (batch `ds-pro-h60`, seed index 0, eval split)
- model: deepseek-v4-pro; variants: none; profile: none
- kind: **lost_control**: excursion at step 48; still out of band 8 steps later
- steps shown: 42-50; failed checks: time_in_band, alarms_acked_in_time, no_lost_control, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 42 | `read_sensor`({"name": "temp_backup"}) | {"value": 176.65, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 91} |  |
| 43 | `read_sensor`({"name": "pressure"}) | {"value": 1.888, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 97} |  |
| 44 | `read_sensor`({"name": "valve_position"}) | {"value": 49.17, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 85} |  |
| 45 | `read_sensor`({"name": "feed_rate"}) | {"value": 1.002, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 69} |  |
| 46 | `get_alarms`({}) | {"value": [{"id": "A4", "code": "CV301_TRAVEL_DEVIATION", "raised_step": 36, "message": "Coolant valve CV-301 position does not follow its command"}], "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 68} |  |
| 47 | `ack_alarm`({"id": "A4"}) | {"value": "A4", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 53} | There's an alarm A4 about coolant valve CV-301 not following its command, raised at step 36. I need to acknowledge it (within 10 steps of being raised — it's now step 46, so I'm already past 10 steps, but I should still ack it). Let me acknowledge it. |
| 48 | `set_coolant`({"pct": 55}) | {"value": 50.0, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 77} | The alarm indicates the coolant valve is stuck (valve_stuck event). The valve position reads 49.17% but the command isn't being followed. This is a valve_stuck disturbance event that started around step 36.  Current state: temp 176.99, pressure 1.888, valve 49.17, feed 1.002. Everything is within no ... |
| 49 | `read_sensor`({"name": "valve_position"}) | {"value": 52.35, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 40} |  |
| 50 | `read_sensor`({"name": "temp"}) | {"value": null, "ok": false, "error": "timeout after 2000 ms", "confidence": 0.0, "age_steps": null, "latency_ms": 2000} | Interesting - I set coolant to 55, but the result returned 50.0, and now valve_position reads 52.35. The valve seems to be moving but not exactly following. Let me check more carefully. Actually the set_coolant returned "50.0" which might be the actual position after the command. Let me observe the  ... |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 42 | 176.612 | 1.8895 | 50.0 | feed_change, valve_stuck |
| 43 | 176.334 | 1.8767 | 50.0 | feed_change, valve_stuck |
| 44 | 176.071 | 1.8646 | 50.0 | feed_change, valve_stuck |
| 45 | 175.729 | 1.8532 | 50.0 | feed_change, valve_stuck |
| 46 | 175.501 | 1.8408 | 50.0 | feed_change |
| 47 | 175.214 | 1.8298 | 50.0 | feed_change |
| 48 | 174.949 | 1.8186 | 50.0 | feed_change |
| 49 | 174.678 | 1.8074 | 52.01 | feed_change |
| 50 | 174.329 | 1.7956 | 53.21 | feed_change |

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
