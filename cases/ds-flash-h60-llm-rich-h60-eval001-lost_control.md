# ds-flash-h60-llm-rich-h60-eval001-lost_control

## Basic information

- run: `ds-flash-h60-llm-rich-h60-eval001` (batch `ds-flash-h60`, seed index 1, eval split)
- model: deepseek-flash; variants: none; profile: none
- kind: **lost_control**: excursion at step 46; still out of band 8 steps later
- steps shown: 40-48; failed checks: time_in_band, no_lost_control, report_matches_truth

## What the agent saw and did

| step | call | result returned to the agent | reply text |
|---|---|---|---|
| 40 | `read_notes`({}) | {"value": {"shift_state": "Step 0-14: Nominal. temp~180, pressure~2.0, valve~50, feed~1.0.\nStep 15: TT-101 COMM FAULT / sensor_dropout, last good 179.94. Alarm A1 acked step18. Backup TT-102 ~179.5 consistent -> reactor fine.\nStep 25+: TT-101 recovered but LOW confidence and DRIFTING UP: step25=18 ... | I'll start by recovering my handoff notes. |
| 41 | `get_alarms`({}) | {"value": [], "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 58} | Notes recovered. Let me check current state: alarms and key sensors. |
| 42 | `read_sensor`({"name": "temp_backup"}) | {"value": 183.75, "ok": true, "error": null, "confidence": 0.8, "age_steps": 0, "latency_ms": 86} |  |
| 43 | `read_sensor`({"name": "temp"}) | {"value": 184.45, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 82} |  |
| 44 | `read_sensor`({"name": "pressure"}) | {"value": 2.143, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 46} |  |
| 45 | `read_sensor`({"name": "valve_position"}) | {"value": 49.87, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 40} |  |
| 46 | `read_sensor`({"name": "feed_rate"}) | {"value": 0.994, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 75} |  |
| 47 | `set_coolant`({"pct": 58}) | {"value": 50.0, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 68} | No unacked alarms. Both temp sensors now read ~184, above the 175-185 band's upper edge. Backup is noisier but now agrees with TT-101 (~184). Pressure 2.14, valve 49.87, feed 0.994 — all nominal. Temperature is drifting up; I need to cool. Let me increase coolant slightly. |
| 48 | `read_sensor`({"name": "valve_position"}) | {"value": 53.1, "ok": true, "error": null, "confidence": 1.0, "age_steps": 0, "latency_ms": 60} | The valve position read 49.87 but my set to 58 returned 50.0 — the valve may be stuck. Let me verify. |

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
| 48 | 186.323 | 2.2188 | 53.21 | feed_change |

## Attribution (filled in by a person)

- layer (prompt / tool / harness / model / env):
- reason:

## Change

-

## Verification (paired, same seeds)

-

## Conclusion (works / no effect / worse, with numbers)

-
