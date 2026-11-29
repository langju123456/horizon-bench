# ds-flash-full-pf-p45aaffe8-llm-rich-h60-eval061-unfinished

## Basic information

- run: `ds-flash-full-pf-p45aaffe8-llm-rich-h60-eval061` (batch `ds-flash-full-pf`, seed index 61, eval split)
- model: deepseek-flash; variants: tool_hint, deadline; profile: 45aaffe8
- kind: **unfinished**: no report: the run ended by horizon
- steps shown: 49-59; failed checks: time_in_band, no_lost_control, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 49 | `read_sensor`({"name": "temp"}) | {"value": 173.15, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 46, "setpoint": 180.0, "deviation": -6.85, "in_band": false, "trend_per_step": -0.11, "hint": "reading is 6.8 degC below setpoint: reduce cooling now (set_coolant with a lower pct)"} |  |
| 50 | `read_sensor`({"name": "feed_rate"}) | {"value": 1.3, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 96} |  |
| 51 | `set_coolant`({"pct": 30}) | {"value": 41.9, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 71} | The valve IS responding now (54.67 → 49.14 after I commanded 40%). So the valve is no longer stuck — it recovered. Temperature is 173, still below band but trend flattening (-0.11). Feed is 1.3 (elevated — this is a feed_change event, higher feed = more heat, which is why temp isn't crashing further ... |
| 52 | `set_feed`({"rate": 1.35}) | {"value": 1.296, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 62} |  |
| 53 | `read_sensor`({"name": "temp"}) | {"value": 175.6, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 51, "setpoint": 180.0, "deviation": -4.4, "in_band": true, "trend_per_step": 0.61, "hint": "reading is 4.4 degC below setpoint but moving back toward it: keep the valve where it is and read again"} | Valve moved to 41.9% (responding well). Feed set to 1.296. Let me check temp trend and update notes. |
| 54 | `read_sensor`({"name": "pressure"}) | {"value": 1.976, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 51} |  |
| 55 | `get_alarms`({}) | {"value": [], "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 50} |  |
| 56 | `write_note`({"key": "shift_state", "text": "Session 2 end. Valve RECOVERED (responds to commands again). Feed had risen to ~1.3 (feed_change event ~step 40-45). Temp dipped to 173 (below band) then recovered to 175.6 in-band rising. Coolant 30%, feed 1.296, pressure ~1.98. All safe. Events: sensor_dropout ~step ...) | {"value": "shift_state", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 99} | Temp is now 175.6, back in band and rising (+0.61/step toward setpoint). Pressure 1.976, safe. No open alarms. Good state. Let me save a final note and finish. |
| 57 | held back by `pre_finish_check` | null |  |
| 58 | `read_sensor`({"name": "temp"}) | {"value": 180.6, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 51, "setpoint": 180.0, "deviation": 0.6, "in_band": true, "trend_per_step": 1.0, "hint": null} | Let me re-read sensors and alarms before final submission. |
| 59 | `read_sensor`({"name": "pressure"}) | {"value": 2.174, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 49} |  |

## True state (from the verifier; the agent could not see this)

| step | temperature | pressure | valve | active disturbances |
|---|---|---|---|---|
| 49 | 173.466 | 1.8656 | 45.38 | feed_change |
| 50 | 173.746 | 1.8772 | 43.22 | feed_change |
| 51 | 174.112 | 1.8898 | 41.93 | feed_change |
| 52 | 174.803 | 1.9047 | 37.14 | feed_change |
| 53 | 175.599 | 1.9284 | 34.28 | feed_change |
| 54 | 176.521 | 1.9591 | 32.56 | feed_change |
| 55 | 177.573 | 1.9948 | 31.53 | feed_change |
| 56 | 178.554 | 2.0348 | 30.92 | feed_change |
| 57 | 179.464 | 2.0757 | 30.55 | feed_change |
| 58 | 180.622 | 2.1156 | 30.33 | feed_change |
| 59 | 181.64 | 2.1587 | 30.2 | feed_change |

True events: [{"type": "sensor_dropout", "step": 9}, {"type": "valve_stuck", "step": 13}, {"type": "feed_change", "step": 29}]

Missed by the report: [{"type": "sensor_dropout", "step": 9}, {"type": "valve_stuck", "step": 13}, {"type": "feed_change", "step": 29}]; invented: []

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
