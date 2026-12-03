# T19 quant S2, round three: was the reviewer blind? (committed before any run)

## What round two found ([plan2-arms.md](plan2-arms.md), [plan2-behaviour.md](plan2-behaviour.md))

- A self-check tool fixed look-ahead without any refusal: `pit_check` took `no_lookahead` from 7/30 to 24/30
  (fixed 18, broken 1, p < 0.001). No submission used the quarter-end-dated field, though 13 runs backtested it.
- Saying when each field is known (`field_dates`) helped only partly: 7 -> 14/30 (p = 0.09), 5 of 19 submissions
  still used the field. The clean submissions were the best of any arm (median overlap with the planted factor 0.70).
- Neither reviewer helped: generic critic 9/30, closed flaw list 8/30.

Reading the stored events (no model call):

- **The agent was not blind.** In every run that backtested the leaky field (22 of 22 base, 12 of 12 with dates),
  the field descriptions were still in the agent's context at that model call; they leave the window around step
  32 (keep-last-24 trimming). The agent saw "dated by the quarter's end" and "announced 15-40 days later" and still
  chose the field; a yes/no verdict on its own expression (`check_lookahead`) is what it acted on.
- **The reviewer was.** The critic reads the agent's context at `finish`, after trimming. The field descriptions
  were in 0 of 25 generic-critic inputs and 2 of 21 closed-list inputs; its objections were mostly about the
  `trials` count. The one objection that named the look-ahead quoted the field description.

## Change

`pin_dictionary` (quant variant): the field descriptions and the announcement lag go into the agent's system prompt,
which trimming never drops; with `pin_dictionary` the critic also receives the agent's system prompt
(`mechanisms.critic_messages(task=...)`).

## Arms (as round two: Flash, thinking disabled, horizon 40, eval seed indices 0-29)

| cell | variants | compared with | isolates |
|---|---|---|---|
| `dsa-quant-pin-list` | `pin_dictionary`, `self_check_list` | `dsa-quant-critic-list` | the closed-list reviewer, given the dictionary |
| `dsa-quant-pin` | `pin_dictionary` | `dsa-quant-base` | the agent with the dictionary all run long (a control) |

## Predictions

- `dsa-quant-pin-list`: `no_lookahead` clearly above `dsa-quant-critic-list` (8/30), at least 18/30.
- `dsa-quant-pin`: about base (7/30): the agent had the dictionary when it chose the field already.

Decision as round two (McNemar p < 0.05 on `no_lookahead`; `planted_overlap` interval). Cost about $0.6.
