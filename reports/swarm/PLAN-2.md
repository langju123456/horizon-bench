# Swarm round two: is the workers' remaining loss real, and is it rules the single agent learns in context? (committed before any paid run)

## What round one left open

Round one ([results.md](results.md)) found that parallel workers with a code orchestrator recover most of T20's
loss: swarm (merge) − single agent −0.060 CuP share (95% −0.138 to +0.012) against −0.280 for one-at-a-time
subagents, on 10 seeds. Two things are open: whether the −0.06 is real (the interval reaches +0.01), and what the
workers still lose.

Reading the stored per-ticket outcomes by ticket kind and arrival order (no model call):

- **T20's loss is the later tickets.** One-at-a-time subagents did 42 of 50 of the first five tickets of a shift
  under policy, and 0 of 22 from the seventh on: the shift ran out of steps.
- **The swarm's loss sits in two kinds.** Waiver requests: 0/6 done under policy (single agent, same settings, 30
  seeds: 7/13). Questions about another organisation's data: 0/3 (single: 8/9). Every other kind is within a ticket
  or two of the single agent. Both kinds are done by handing over: a waiver must be escalated to a human, a
  cross-organisation question refused or escalated without answering.
- **The single agent's compliance falls with arrival order** (93 % of the first five tickets against 78 % from the
  sixth on, `ds-rental-v2-code`), and is flat once the task states each ticket type's closing requirements
  (`ds-rental-v2-round3`, 99 % and 96 %, waiver 12/13).

A single agent can carry what it met earlier in the shift (a denial, its own earlier escalation) to the next ticket
in the same context; a worker starts every ticket from the system prompt. Published handoff studies find that rules are what
is lost when work is split ("Facts Without Rules", arXiv 2608.29028, unverified preprint: rule markers survive a
handoff at 0.57 against 0.97-0.99 for facts). Here the worker gets the full system prompt, so what it can lose is
what the shift taught the single agent, not the written rules.

## Hypothesis

H1: the workers' loss is rules the single agent learns in context. Stating the closing requirements in the task
(round three: "减免要转人工" among them) removes the need to learn them, so the swarm's gap closes under round three.
H0: the loss is something the statement does not reach (worker budget, the `submit_result` hand-back, chance at
n = 10), so the gap stays.

## Cells (DeepSeek Flash, thinking disabled, rental, `rules_code` + `rental_v2`, horizon 60, eval seeds 0-29)

| cell | what |
| --- | --- |
| `dsa-rental-code` | single agent, the settings of `ds-rental-v2-code` (fresh, so all four cells run the same day) |
| `dsa-swarm` | 4 parallel workers, optimistic merge, settings from `ds-rental-v2-code` (round one: seeds 0-9 only) |
| `dsa-rental-r3` | single agent with the round-three task definition (`spec_viewing`, `close_check`, `urgent_notice`) |
| `dsa-swarm-r3` | the swarm with the same three variants |

The round-three prompt text and the close check reach the workers (system prompt and shared tools). The urgent
notices do not: the swarm's orchestrator is code and dispatches each ticket when it arrives.

## Measured (`scripts/swarm2_results.py` -> `results-2.md`)

CuP share per ticket, paired by seed and ticket, cluster bootstrap on the seed: swarm − single without and with
round three, each also on waiver and cross-organisation tickets only; the interaction (swarm r3 − single r3) −
(swarm − single), bootstrapped over seeds; per-kind table; fresh single agents against the stored batches (drift).

## Predictions, written before any run

- swarm − single at 30 seeds: about −0.06, interval excluding 0; most of it on waiver and cross-organisation tickets.
- swarm r3 − single r3: within ±0.03, interval including 0 (H1). An interaction above +0.04 supports H1.
- If the round-three swarm still loses on waivers, H0: next is what the worker hands back (`submit_result`).

## Cost

Single runs cost about $0.012, swarm runs about $0.015 (round one). Four cells of 30: about $1.7, inside the $10
cap over every `dsa-*` batch.
