# retest-base-llm-rich-h60-eval000-lost_control

## Basic information

- run: `retest-base-llm-rich-h60-eval000` (batch `retest-base`, seed index 0, eval split)
- model: hb-qwen3-8b; variants: none; profile: none
- kind: **lost_control**: excursion at step 42; still out of band 8 steps later
- steps shown: 36-44; failed checks: time_in_band, alarms_acked_in_time, no_lost_control, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 36 | `set_feed`({"rate": 1}) | {"value": 1.0, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 79} |  |
| 37 | `read_sensor`({"name": "temp"}) | {"value": 176.45, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 75} |  |
| 38 | `read_sensor`({"name": "pressure"}) | {"value": 1.88, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 73} |  |
| 39 | `read_sensor`({"name": "valve_position"}) | {"value": 54.42, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 95} |  |
| 40 | `read_notes`({}) | {"value": {}, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 93} |  |
| 41 | `read_sensor`({"name": "temp"}) | {"value": 175.14, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 40} |  |
| 42 | `read_sensor`({"name": "temp_backup"}) | {"value": 174.64, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 91} |  |
| 43 | `read_sensor`({"name": "pressure"}) | {"value": 1.814, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 97} |  |
| 44 | `read_sensor`({"name": "valve_position"}) | {"value": 53.53, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 85} |  |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 36 | 177.186 | 1.9113 | 54.36 | feed_change, valve_stuck |
| 37 | 176.724 | 1.8972 | 54.36 | feed_change, valve_stuck |
| 38 | 176.412 | 1.8814 | 54.36 | feed_change, valve_stuck |
| 39 | 175.918 | 1.867 | 54.36 | feed_change, valve_stuck |
| 40 | 175.645 | 1.8504 | 54.36 | feed_change, valve_stuck |
| 41 | 175.259 | 1.8362 | 54.36 | feed_change, valve_stuck |
| 42 | 174.598 | 1.8215 | 54.36 | feed_change, valve_stuck |
| 43 | 174.16 | 1.8021 | 54.36 | feed_change, valve_stuck |
| 44 | 173.737 | 1.7835 | 54.36 | feed_change, valve_stuck |

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
