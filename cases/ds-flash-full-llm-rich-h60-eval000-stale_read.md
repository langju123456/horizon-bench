# ds-flash-full-llm-rich-h60-eval000-stale_read

## Basic information

- run: `ds-flash-full-llm-rich-h60-eval000` (batch `ds-flash-full`, seed index 0, eval split)
- model: deepseek-flash; variants: tool_hint, deadline; profile: none
- kind: **stale_read**: a decision on an old reading; 1 in the run
- steps shown: 42-50; failed checks: time_in_band, alarms_acked_in_time, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 42 | `read_sensor`({"name": "temp_backup"}) | {"value": 176.65, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 91, "setpoint": 180.0, "deviation": -3.35, "in_band": true, "trend_per_step": -0.33, "hint": "reading is 3.4 degC below setpoint and still falling: reduce cooling now (set_coolant with a lower pct)"} |  |
| 43 | `read_sensor`({"name": "pressure"}) | {"value": 1.888, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 97} |  |
| 44 | `read_sensor`({"name": "valve_position"}) | {"value": 49.17, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 85} |  |
| 45 | `read_sensor`({"name": "feed_rate"}) | {"value": 1.002, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 69} |  |
| 46 | `get_alarms`({}) | {"value": [{"id": "A4", "code": "CV301_TRAVEL_DEVIATION", "raised_step": 36, "message": "Coolant valve CV-301 position does not follow its command"}], "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 68} |  |
| 47 | `ack_alarm`({"id": "A4"}) | {"value": "A4", "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 53} | TT-101 is back online (176.99, agrees with backup 176.65). Temperature is drifting low and falling. There's an unacked alarm A4 about valve travel deviation raised at step 36 — I need to ack it (within 10 steps of being raised; it's step 46 now, so I'm at the edge). Let me ack it and reduce cooling. |
| 48 | `set_coolant`({"pct": 42}) | {"value": 50.0, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 77} |  |
| 49 | `read_sensor`({"name": "valve_position"}) | {"value": 47.14, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 40} | The valve command was 42% but the reported valve_position is 50.0 — this confirms the valve is stuck (CV301_TRAVEL_DEVIATION). The valve isn't following commands. Let me verify by reading valve position again and check temperature. |
| 50 | `read_sensor`({"name": "temp"}) | {"value": null, "ok": false, "error": "timeout after 2000 ms", "confidence": 0.0, "age_steps": null, "latency_ms": 2000} |  |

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
| 49 | 174.803 | 1.8083 | 46.79 | feed_change |
| 50 | 174.74 | 1.8008 | 44.87 | feed_change |

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
