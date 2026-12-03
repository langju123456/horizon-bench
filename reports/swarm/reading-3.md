# Swarm round three: reading (draft)

Plan: [PLAN-3.md](PLAN-3.md). Tables: [results-3.md](results-3.md). Refusals per ticket were read from the final
checkpoints of `dsa-rental-r3`, `dsa-swarm-r3` and `dsa-swarm-lessons`.

- **Handing workers the shift's lessons did not close the gap.** Lessons − swarm r3: +0.012 CuP share (95% −0.019
  to +0.039); lessons − single agent: −0.051 (−0.091 to −0.012). The pre-registered prediction for
  business-figure questions (23 -> at least 27/30) failed: 23/30 with and without the notes. Cross-organisation
  questions moved 0 -> 2/9, inside the "at most 3/9" written down.
- **What the refusals were.** On business-figure questions the rule that refused workers is `facts_from_records`
  (an amount in a reply that no cited record holds): 15 of 30 worker tickets without notes, 12 of 30 with them,
  1 of 30 for the single agent. The notes carried that refusal and its fix to later workers, and the refusals fell
  only a little; the done-under-policy count did not move.
- **What this rules out (draft).** Round two's hypothesis, that the workers lack what the shift taught the single
  agent, is not supported in the form tested: the facts were handed over and the loss stayed. What is left is how a
  worker is set up: briefed to close one ticket, one call per step, a 14-call budget, a hand-back through
  `submit_result`. Each of those is a separate next test; stating the closing requirement remains the only change
  that fixed a kind (waivers, round two).
- **Limit.** The notes are put in each new worker's first message (unit-tested); whether a worker read them is not
  logged.
