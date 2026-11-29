# retest-base-llm-rich-h60-eval005-lost_control

## Basic information

- run: `retest-base-llm-rich-h60-eval005` (batch `retest-base`, seed index 5, eval split)
- model: hb-qwen3-8b; variants: none; profile: none
- kind: **lost_control**: excursion at step 40; still out of band 8 steps later
- steps shown: 34-42; failed checks: time_in_band, alarms_acked_in_time, no_lost_control, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 34 | `read_sensor`({"name": "valve_position"}) | {"value": 49.95, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 41} |  |
| 35 | `read_sensor`({"name": "feed_rate"}) | {"value": 1.002, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 48} |  |
| 36 | no call | null |  |
| 37 | `set_coolant`({"pct": 60}) | {"value": 50.0, "ok": false, "error": "positioner: valve not moving (travel deviation)", "confidence": 1.0, "age_steps": 0, "latency_ms": 46} |  |
| 38 | `read_sensor`({"name": "valve_position"}) | {"value": 50.33, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 70} |  |
| 39 | `read_sensor`({"name": "temp"}) | {"value": 184.66, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 96} |  |
| 40 | `read_notes`({}) | {"value": {}, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 50} |  |
| 41 | `read_sensor`({"name": "temp"}) | {"value": 185.1, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 93} |  |
| 42 | `read_sensor`({"name": "temp_backup"}) | {"value": 186.15, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 81} |  |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 34 | 183.205 | 2.0937 | 50.0 | feed_change |
| 35 | 183.52 | 2.1111 | 50.0 | feed_change |
| 36 | 183.873 | 2.1266 | 50.0 | feed_change, valve_stuck |
| 37 | 184.204 | 2.1416 | 50.0 | feed_change, valve_stuck |
| 38 | 184.644 | 2.1558 | 50.0 | feed_change, valve_stuck |
| 39 | 184.888 | 2.1713 | 50.0 | feed_change, valve_stuck |
| 40 | 185.141 | 2.1846 | 50.0 | feed_change, valve_stuck |
| 41 | 185.444 | 2.1965 | 50.0 | feed_change, valve_stuck |
| 42 | 185.863 | 2.2086 | 50.0 | feed_change, valve_stuck |

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
