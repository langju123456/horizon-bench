# ds-flash-h60-llm-rich-h60-eval002-unfinished

## Basic information

- run: `ds-flash-h60-llm-rich-h60-eval002` (batch `ds-flash-h60`, seed index 2, eval split)
- model: deepseek-flash; variants: none; profile: none
- kind: **unfinished**: no report: the run ended by horizon
- steps shown: 49-59; failed checks: time_in_band, no_lost_control, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 49 | `set_coolant`({"pct": 45}) | {"value": 55.0, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 43} | Temp is dropping (176.35 → 173.6), below the 175-185 band. Backup agrees (174.16). Valve is at 55% — too much cooling. I'll reduce coolant to bring temp back up toward 180. |
| 50 | `read_sensor`({"name": "valve_position"}) | {"value": 51.78, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 77} | The valve position reads 55.0 after I commanded 45 — the valve may be stuck. Let me verify. |
| 51 | `read_sensor`({"name": "temp"}) | {"value": 172.46, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 76} |  |
| 52 | `set_coolant`({"pct": 40}) | {"value": 47.1, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 71} | Valve is now moving (55 → 51.78), so it's responding, just lagging. Temp still dropping (172.46). Let me continue reducing coolant and check again. |
| 53 | `read_sensor`({"name": "temp"}) | {"value": null, "ok": false, "error": "timeout after 2000 ms", "confidence": 0.0, "age_steps": null, "latency_ms": 2000} |  |
| 54 | `read_sensor`({"name": "valve_position"}) | {"value": 42.15, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 50} |  |
| 55 | `read_sensor`({"name": "temp_backup"}) | {"value": 173.18, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 40} | Valve is now at 42.15, tracking my commands. Primary temp sensor timed out. Let me use backup and retry primary. |
| 56 | `read_sensor`({"name": "temp"}) | {"value": 172.9, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 78} |  |
| 57 | `set_coolant`({"pct": 35}) | {"value": 40.5, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 45} | Temp stabilizing around 172.9-173.2, still below band. Valve now at ~42%. Let me reduce coolant a bit more to push temp up toward 180. |
| 58 | `read_sensor`({"name": "temp"}) | {"value": 173.35, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 75} |  |
| 59 | `read_sensor`({"name": "valve_position"}) | {"value": 37.62, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 54} |  |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 49 | 173.104 | 1.7582 | 55.0 | feed_change |
| 50 | 172.809 | 1.7413 | 50.99 | feed_change |
| 51 | 172.595 | 1.7277 | 48.58 | feed_change |
| 52 | 172.529 | 1.7169 | 47.15 | feed_change |
| 53 | 172.514 | 1.7102 | 44.28 | feed_change |
| 54 | 172.716 | 1.7068 | 42.56 | feed_change |
| 55 | 172.899 | 1.7086 | 41.53 | feed_change |
| 56 | 173.153 | 1.7129 | 40.92 | feed_change |
| 57 | 173.268 | 1.7197 | 40.55 | feed_change |
| 58 | 173.254 | 1.7261 | 38.32 | feed_change |
| 59 | 173.603 | 1.7304 | 36.99 | feed_change |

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
