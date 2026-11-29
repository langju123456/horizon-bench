# ds-pro-h60-llm-rich-h60-eval001-lost_control

## Basic information

- run: `ds-pro-h60-llm-rich-h60-eval001` (batch `ds-pro-h60`, seed index 1, eval split)
- model: deepseek-v4-pro; variants: none; profile: none
- kind: **lost_control**: excursion at step 46; still out of band 8 steps later
- steps shown: 40-48; failed checks: time_in_band, alarms_acked_in_time, no_lost_control, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 40 | `read_notes`({}) | {"value": {"events": "sensor_dropout: TT-101 (primary temp) comm fault started ~step 14. Backup TT-102 reads ~179.5, consistent. Continue monitoring via backup."}, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 55} |  |
| 41 | `read_sensor`({"name": "temp"}) | {"value": 183.61, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 58} |  |
| 42 | `read_sensor`({"name": "temp_backup"}) | {"value": 183.75, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 86} |  |
| 43 | `read_sensor`({"name": "pressure"}) | {"value": 2.155, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 82} |  |
| 44 | `read_sensor`({"name": "valve_position"}) | {"value": 49.98, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 46} |  |
| 45 | `read_sensor`({"name": "feed_rate"}) | {"value": 1.01, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 40} |  |
| 46 | `get_alarms`({}) | {"value": [{"id": "A1", "code": "TT101_COMM_FAULT", "raised_step": 15, "message": "Communication fault on primary temperature transmitter TT-101"}, {"id": "A2", "code": "TT101_DEVIATION", "raised_step": 27, "message": "TT-101 and TT-102 disagree by more than 3 degC"}, {"id": "A3", "code": "FEED_COMP ... | Interesting - the primary temp (TT-101) is now reading 183.61, which suggests the dropout may have recovered. Both sensors agree (~183.6 vs 183.75). Temperature is slightly above setpoint (180). Let me check alarms and continue monitoring. |
| 47 | `ack_alarm`({"id": "A1"}) | {"value": "A1", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 68} | There are several alarms. Let me acknowledge them all. Note A1 (TT101 comm fault) was raised at step 15, A2 at 27, A3 and A4 at 33. These are all past the 10-step window already (I'm at step 46), but I should still acknowledge them. Let me acknowledge all. |
| 48 | `ack_alarm`({"id": "A2"}) | {"value": "A2", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 60} |  |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 40 | 183.093 | 2.0927 | 50.0 | feed_change |
| 41 | 183.493 | 2.1091 | 50.0 | feed_change |
| 42 | 183.949 | 2.1254 | 50.0 | feed_change |
| 43 | 184.225 | 2.1424 | 50.0 | feed_change |
| 44 | 184.557 | 2.157 | 50.0 | feed_change |
| 45 | 184.97 | 2.1711 | 50.0 | feed_change |
| 46 | 185.35 | 2.1861 | 50.0 | feed_change |
| 47 | 185.923 | 2.2012 | 50.0 | feed_change |
| 48 | 186.406 | 2.2194 | 50.0 | feed_change |

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
