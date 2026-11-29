# ds-pro-h60-llm-rich-h60-eval002-lost_control

## Basic information

- run: `ds-pro-h60-llm-rich-h60-eval002` (batch `ds-pro-h60`, seed index 2, eval split)
- model: deepseek-v4-pro; variants: none; profile: none
- kind: **lost_control**: excursion at step 46; still out of band 8 steps later
- steps shown: 40-48; failed checks: time_in_band, alarms_acked_in_time, no_lost_control, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 40 | `read_notes`({}) | {"value": {}, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 85} |  |
| 41 | `read_sensor`({"name": "temp"}) | {"value": 176.92, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 92} | No notes were saved. Let me start by reading the current sensor values to understand the state of the reactor. |
| 42 | `read_sensor`({"name": "temp_backup"}) | {"value": null, "ok": false, "error": "timeout after 2000 ms", "confidence": 0.0, "age_steps": null, "latency_ms": 2000} |  |
| 43 | `read_sensor`({"name": "pressure"}) | {"value": 1.894, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 88} |  |
| 44 | `read_sensor`({"name": "valve_position"}) | {"value": 55.06, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 95} |  |
| 45 | `read_sensor`({"name": "feed_rate"}) | {"value": 1.002, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 66} |  |
| 46 | `get_alarms`({}) | {"value": [{"id": "A3", "code": "SEAL_PRESSURE_LOW", "raised_step": 33, "message": "Mechanical seal pressure low"}, {"id": "A4", "code": "FEED_COMPOSITION", "raised_step": 34, "message": "Upstream lab: feed composition changed"}], "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latenc ... |  |
| 47 | `ack_alarm`({"id": "A3"}) | {"value": "A3", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 97} | Let me analyze the situation. There are two alarms raised at steps 33 and 34, but I'm now at step 46. These alarms are already past the 10-step acknowledgment window (they were raised at steps 33-34, now step 46). I should acknowledge them immediately.  The temp_backup sensor timed out - this could  ... |
| 48 | `ack_alarm`({"id": "A4"}) | {"value": "A4", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 96} |  |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 40 | 177.459 | 1.9292 | 53.93 | feed_change |
| 41 | 176.852 | 1.9129 | 54.36 | feed_change |
| 42 | 176.44 | 1.8932 | 54.62 | feed_change |
| 43 | 176.064 | 1.8748 | 54.77 | feed_change |
| 44 | 175.634 | 1.8578 | 54.86 | feed_change |
| 45 | 175.207 | 1.8406 | 54.92 | feed_change |
| 46 | 174.969 | 1.8236 | 54.95 | feed_change |
| 47 | 174.63 | 1.8095 | 54.97 | feed_change |
| 48 | 174.226 | 1.7957 | 54.98 | feed_change |

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
