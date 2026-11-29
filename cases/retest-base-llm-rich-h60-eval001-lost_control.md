# retest-base-llm-rich-h60-eval001-lost_control

## Basic information

- run: `retest-base-llm-rich-h60-eval001` (batch `retest-base`, seed index 1, eval split)
- model: hb-qwen3-8b; variants: none; profile: none
- kind: **lost_control**: excursion at step 50; still out of band 8 steps later
- steps shown: 44-52; failed checks: time_in_band, alarms_acked_in_time, no_lost_control, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 44 | `ack_alarm`({"id": "A2"}) | {"value": "A2", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 46} |  |
| 45 | `ack_alarm`({"id": "A3"}) | {"value": "A3", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 40} |  |
| 46 | `ack_alarm`({"id": "A4"}) | {"value": "A4", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 75} |  |
| 47 | `read_sensor`({"name": "pressure"}) | {"value": 1.847, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 68} |  |
| 48 | `read_sensor`({"name": "valve_position"}) | {"value": 69.86, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 60} |  |
| 49 | `read_sensor`({"name": "feed_rate"}) | {"value": 1.004, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 96} |  |
| 50 | no call | null |  |
| 51 | `set_coolant`({"pct": 55}) | {"value": 70.0, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 80} |  |
| 52 | `read_sensor`({"name": "temp"}) | {"value": 174.56, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 51} |  |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 44 | 176.725 | 1.9019 | 69.83 | feed_change |
| 45 | 176.357 | 1.8852 | 69.9 | feed_change |
| 46 | 175.96 | 1.8693 | 69.94 | feed_change |
| 47 | 175.76 | 1.8534 | 69.96 | feed_change |
| 48 | 175.475 | 1.8407 | 69.98 | feed_change |
| 49 | 175.343 | 1.8286 | 69.99 | feed_change |
| 50 | 174.958 | 1.8192 | 69.99 | feed_change |
| 51 | 174.787 | 1.8075 | 70.0 | feed_change |
| 52 | 174.535 | 1.7988 | 63.98 | feed_change |

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
