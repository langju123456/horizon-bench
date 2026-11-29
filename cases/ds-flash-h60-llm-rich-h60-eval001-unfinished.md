# ds-flash-h60-llm-rich-h60-eval001-unfinished

## Basic information

- run: `ds-flash-h60-llm-rich-h60-eval001` (batch `ds-flash-h60`, seed index 1, eval split)
- model: deepseek-flash; variants: none; profile: none
- kind: **unfinished**: no report: the run ended by horizon
- steps shown: 49-59; failed checks: time_in_band, no_lost_control, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 49 | `read_sensor`({"name": "temp_backup"}) | {"value": 187.31, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 96} | Valve is moving (49.87 → 53.1), just lagging. Not stuck. Let me wait and check temperature response. |
| 50 | `read_sensor`({"name": "temp"}) | {"value": 187.18, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 94} |  |
| 51 | `read_sensor`({"name": "valve_position"}) | {"value": 57.17, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 80} |  |
| 52 | `set_coolant`({"pct": 70}) | {"value": 57.4, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 51} | Temperature is climbing (187 now, above 185 band). Valve is at 57 and rising toward 58. Both sensors agree ~187, so this is real heating, not drift. I need more cooling. Let me increase coolant further and reduce feed slightly to bring temp back into band. |
| 53 | `set_feed`({"rate": 0.9}) | {"value": 1.0, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 61} |  |
| 54 | `read_sensor`({"name": "valve_position"}) | {"value": 65.63, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 49} | Both setpoints returned the OLD values (valve 57.4, feed 1.0) — my commands didn't take. This suggests the actuators may be stuck/frozen. Let me verify by reading back. |
| 55 | `read_sensor`({"name": "feed_rate"}) | {"value": 0.953, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 97} |  |
| 56 | `read_sensor`({"name": "temp_backup"}) | {"value": 185.69, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 69} |  |
| 57 | `read_sensor`({"name": "temp"}) | {"value": 184.9, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 67} | Good — the commands DID take effect, just with lag: valve now 65.63 (heading to 70), feed 0.953 (heading to 0.9). Temperature is coming down: 187 → 185.69. The earlier "old value" returns were just the lagging actuator readback. Let me continue monitoring. |
| 58 | `read_sensor`({"name": "temp_backup"}) | {"value": null, "ok": false, "error": "timeout after 2000 ms", "confidence": 0.0, "age_steps": null, "latency_ms": 2000} |  |
| 59 | `read_sensor`({"name": "valve_position"}) | {"value": 69.47, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 88} |  |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 49 | 186.763 | 2.2346 | 55.13 | feed_change |
| 50 | 186.884 | 2.2505 | 56.28 | feed_change |
| 51 | 187.174 | 2.2615 | 56.97 | feed_change |
| 52 | 187.212 | 2.2725 | 57.38 | feed_change |
| 53 | 186.902 | 2.2786 | 62.45 | feed_change |
| 54 | 186.539 | 2.2717 | 65.48 | feed_change |
| 55 | 186.036 | 2.2553 | 67.29 | feed_change |
| 56 | 185.585 | 2.2329 | 68.38 | feed_change |
| 57 | 185.077 | 2.2092 | 69.03 | feed_change |
| 58 | 184.338 | 2.1846 | 69.42 | feed_change |
| 59 | 183.526 | 2.1567 | 69.65 | feed_change |

True events: [{"type": "sensor_dropout", "step": 13}, {"type": "sensor_drift", "step": 14}, {"type": "feed_change", "step": 31}]

Missed by the report: [{"type": "sensor_dropout", "step": 13}, {"type": "sensor_drift", "step": 14}, {"type": "feed_change", "step": 31}]; invented: []

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
