# T5 two agents split by pace: plan (committed before any run)

Question: one model does two jobs with different paces, fast temperature control and slow alarms, notes and the
report. Does giving each its own agent (own context, own tools, a fixed schedule, messages through an inbox) do
better than one agent, and what does it cost?

All cells: DeepSeek Flash, thinking disabled, rich tools, horizon 60, eval seed indices 0-29, the shared `ds-*`
cap. Base: `ds-flash-h60` (part 1).

| cell | change |
|---|---|
| ds-flash-split | variant `split`: controller (read_sensor, set_coolant, set_feed) on most steps; supervisor (read_sensor, get_alarms, ack_alarm, write_note, read_notes, finish) every 4th step and the last 3 steps of each session and of the run; both have send_message |
| ds-flash-split-k8 | variant `split_k8`: the same with the supervisor every 8th step |

Measured, paired by seed against the base: kept control, time in band, late alarms, called finish, report
correct, invented events, tokens per role, cost, messages sent. Binary outcomes by the exact McNemar test (p < 0.05);
the rest with paired bootstrap intervals. "Extra USD per point" is computed only for outcomes that differ
significantly; otherwise the report says the difference is within noise.
