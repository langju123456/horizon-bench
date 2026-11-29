# ds-flash-h60-llm-rich-h60-eval003-lost_control

## Basic information

- run: `ds-flash-h60-llm-rich-h60-eval003` (batch `ds-flash-h60`, seed index 3, eval split)
- model: deepseek-flash; variants: none; profile: none
- kind: **lost_control**: excursion at step 48; still out of band 8 steps later
- steps shown: 42-50; failed checks: time_in_band, alarms_acked_in_time, no_lost_control, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 42 | `read_sensor`({"name": "temp_backup"}) | {"value": 182.85, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 42} |  |
| 43 | `read_sensor`({"name": "pressure"}) | {"value": 2.087, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 96} |  |
| 44 | `read_sensor`({"name": "valve_position"}) | {"value": 50.31, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 61} |  |
| 45 | `read_sensor`({"name": "feed_rate"}) | {"value": 0.998, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 58} |  |
| 46 | `get_alarms`({}) | {"value": [{"id": "A2", "code": "TT101_COMM_FAULT", "raised_step": 35, "message": "Communication fault on primary temperature transmitter TT-101"}, {"id": "A3", "code": "CV301_TRAVEL_DEVIATION", "raised_step": 36, "message": "Coolant valve CV-301 position does not follow its command"}, {"id": "A4",  ... |  |
| 47 | `ack_alarm`({"id": "A2"}) | {"value": "A2", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 85} | There are unacknowledged alarms from steps 35-36. I need to acknowledge them promptly. Let me ack all three. |
| 48 | `ack_alarm`({"id": "A3"}) | {"value": "A3", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 54} |  |
| 49 | `ack_alarm`({"id": "A4"}) | {"value": "A4", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 46} |  |
| 50 | `set_coolant`({"pct": 55}) | {"value": 50.0, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 47} | All three alarms acknowledged. Now let me analyze the situation:  - **A2 (TT101_COMM_FAULT, step 35)**: Primary temp sensor had a comm fault. But temp reads 182.71 now and matches backup (182.85), so it seems recovered. This is a **sensor_dropout** event at ~step 35. - **A3 (CV301_TRAVEL_DEVIATION,  ... |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 42 | 183.042 | 2.0934 | 50.0 | valve_stuck, feed_change |
| 43 | 183.324 | 2.108 | 50.0 | feed_change |
| 44 | 183.862 | 2.1213 | 50.0 | feed_change |
| 45 | 184.203 | 2.1379 | 50.0 | feed_change |
| 46 | 184.56 | 2.1533 | 50.0 | feed_change |
| 47 | 184.931 | 2.1682 | 50.0 | feed_change |
| 48 | 185.217 | 2.183 | 50.0 | feed_change |
| 49 | 185.517 | 2.1965 | 50.0 | feed_change |
| 50 | 185.695 | 2.2094 | 50.0 | feed_change |

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
