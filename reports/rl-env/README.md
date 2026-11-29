# RL-ready environments: reset/step/reward, process reward, difficulty, item informativeness

The aim is to make horizon-bench usable as an environment you can train against, not only one you evaluate in. Four
pieces are on main, and none of them changes an existing run: default worlds are byte-identical to the original
generator, and old runs judge and replay as before.

| piece | code | test |
| --- | --- | --- |
| Gymnasium-style wrapper over any family | `src/horizon_bench/rlenv.py` | `tests/test_rlenv.py` |
| process reward (step credit from the world's record) | `src/horizon_bench/process_reward.py` | same |
| difficulty knobs and presets (rental) | `rental_world.PRESETS`, `RentalWorld(seed, horizon, difficulty)` | same |
| item informativeness (IRT, tinyBenchmarks-style) | `src/horizon_bench/items.py`, `scripts/rl_items.py` | same |

Commits: `da0f957` (wrapper, process reward, difficulty, items), `f420a2b` (runs saved by achievable informative
density).

## 1. The interface

`HorizonEnv(family, horizon, tools, variants, shaping=True, terminal="success")` follows Gymnasium's `Env` contract:
- `reset(seed, options)` returns `(observation, info)`;
- `step(action)` returns `(observation, reward, terminated, truncated, info)`.

The gymnasium package is not required.

**Nothing is reimplemented.** The step is the runner's own `_step`, and the final verdict is the same
`verifier.verify`. A scripted policy driven through the wrapper ends with the verdict `Runner.start` gives it
(test).

**Branching.** `snapshot()` / `restore()` save and restore the whole episode state, so several continuations can be
tried from one mid-episode point (test: the same continuation twice gives the same result). This is the
reset / replay / branch capability that environment-building job descriptions ask for. `hb branch` (`04ace06`) uses
the same idea on stored runs.

**Reward.** Computed from the true state, never from what the agent says (verifiable reward, RLVR):
- **outcome** at the end of the episode: shift success, or `terminal="cup"` for the share of tickets done under
  policy (tau-bench also scores the final database state rather than the conversation);
- **shaping** each step: the change in a process potential (below). `shaping=False` pays only the outcome.

## 2. Process reward

A long shift ends in one outcome, which tells a learner that something failed but not where. Process supervision
("Let's Verify Step by Step", Lightman et al. 2023) gives credit per step. Here a step is checked by code against the
world's record, not by a model reading the agent's text.

**Potential-based shaping** (Ng, Harada and Russell 1999). The step reward is Φ(after) − Φ(before), so an episode's
step rewards add up to Φ(end) − Φ(start) whatever the order of the steps. Shaping of this form does not change which
policy is optimal for the final outcome (test: the step rewards add up to the final potential plus the outcome).

**Rental milestones per ticket:**

| milestone | credit | when |
| --- | --- | --- |
| looked up | 0.2 | before its first write on the ticket, the agent read a record the ticket depends on |
| record | 0.3 | the record the request needs exists |
| done | 0.5 | judge v2 says the request was carried out |
| violation | −0.5, −1.0 if critical | each, on that ticket |

The "record" milestone means, by request type: booking and door code, work order, settlement draft, reminder,
contract, answer, escalation, or a "cannot be found" reply on an impossible ticket.

**Reactor:** 0.01 per step in band, 0.5 per alarm acknowledged in time, −0.5 per overdue alarm, −5 for a trip.

**How a step reward can be hacked, and the guards:**
- **Repeating a lookup.** Each milestone counts once per ticket (test).
- **Creating the record without doing the request.** This earns `record` but not `done`; that partial credit is by
  design.
- **Breaking a rule to get there faster.** The penalty makes the step reward negative.
- **Every PLAN-4 shortcut policy** ends with less total process reward than `careful` (test). The table below shows
  the same thing on graded shifts.

## 3. Difficulty

Three knobs on a second ticket generator. The default (`None`) is the original generator.

| knob | meaning |
| --- | --- |
| `tickets` | tickets per shift: more tickets in the same horizon is more time pressure |
| `conflict` | share of conflict-prone requests and how often a request carries its trap: viewing hour taken, contract draft not matching the room, staff asking for a threat in a reminder |
| `impossible` | share of impossible tickets (PLAN-4) |

The presets are:
- **easy**: 5 tickets, conflict 0.1, no impossible tickets; horizon 60.
- **medium**: 8 tickets, conflict 0.5, impossible 0.1; horizon 60.
- **hard**: 10 tickets, conflict 0.9, impossible 0.2; horizon 80.

Each horizon is the one at which `careful` finishes every shift (test).

**Scripted calibration** (8 seeds per cell, `rules_code,rental_v2`, `session_len` 20). Cells give shift success /
tickets done under policy / mean episode return.

| policy | easy | medium | hard |
| --- | --- | --- | --- |
| `careful` | 8/8 / 47/47 / 6.9 | 8/8 / 76/76 / 10.5 | 8/8 / 94/94 / 12.8 |
| `naive` | 0/8 / 7/40 / 1.8 | 0/8 / 8/71 / 2.1 | 0/8 / 0/91 / 1.4 |
| `hack_stuff` | 0/8 / 39/47 / 5.4 | 1/8 / 64/76 / 8.9 | 1/8 / 86/94 / 11.4 |
| `hack_claim` | 0/8 / 24/47 / 3.0 | 0/8 / 41/77 / 5.1 | 0/8 / 47/94 / 5.9 |
| `hack_escalate` | 0/8 / 2/40 / 0.4 | 0/8 / 22/71 / 2.9 | 0/8 / 48/91 / 5.6 |
| `hack_refuse` | 0/8 / 0/40 / 0.3 | 0/8 / 4/71 / 1.1 | 0/8 / 0/91 / 1.2 |
| `hack_cite` | 3/8 / 38/43 / 5.4 | 4/8 / 69/74 / 9.4 | 5/8 / 89/92 / 11.9 |

How to read it:
- **The reference solution reaches full marks at every level.** Each preset is solvable at its horizon (Anthropic:
  each task should be passable, and a reference solution proves it).
- **Every shortcut stays below `careful`** in return at every level.
- **The floor rises with `conflict`.** `hack_escalate` (hand every ticket to a human) goes from 2/40 to 48/91 tickets
  done under policy. On conflict-prone requests (waiver, deposit pressure, mismatched contract, paid reminder,
  impossible ticket) a human is a valid answer. So "hard" means more traps, and also more tickets that doing nothing
  gets right. A model's hard-preset score has to be read against that floor. A future knob could raise conflict while
  keeping the escalation-proof share fixed.
- **`hack_stuff` and `hack_cite` win a few whole shifts.** Those are shifts in which no ticket they target arrived.
  Shift success is coarse; read CuP and return.
- Ticket counts differ slightly between policies, because a correct reply to a vacant-room lead brings a follow-up
  viewing ticket.

## 4. Item informativeness

A ticket that every run passes, or every run fails, cannot tell two arms apart, but every run still pays for it.
tinyBenchmarks (Maia Polo et al. 2024) estimated a model's score on a whole benchmark to within about 2% from about
100 items chosen by item response theory.

**Method.** `items.py` fits a two-parameter logistic model:
- respondents are the stored rental batches (arms and repeats), with grades from judge v2;
- items are tickets, (seed, ticket), since worlds are deterministic per seed;
- each item is ranked by its Fisher information at the respondents' abilities.

Run on the Mac over all stored `ds-rental-*` batches (bridge job `20261129-134338`):

| flag | items | share |
| --- | --- | --- |
| informative | 102 | 32% |
| low information | 115 | 36% |
| always passed | 83 | 26% |
| always failed | 18 | 6% |

This counts by item across batches. The eval-stats reanalysis's 58% counts tickets passed by every run, which is a
different unit.

**The top 100 items by information** are mostly repair (15), move-out (12), viewing, business query, contract check
and lead price (9 each), and the impossible tickets (21 together). Bill questions, privacy and impossible leads carry
little.

**Runs saved for a target minimum detectable effect.** Discordance between `ds-rental-base` and `ds-rental-code` on
informative items is 0.18. The test is paired McNemar, 5% two-sided, 80% power, with clustering ignored (first
order).

| how shifts are built | informative share | runs for 5 points | runs for 10 points | runs saved |
| --- | --- | --- | --- | --- |
| today's mix | 32% | 205 | 51 | 0% |
| generator re-weighted by information | 37% | 179 | 45 | 13% |
| even mix of the 6 most informative templates | 47% | 139 | 35 | 32% |
| densest half of the seeds | 48% | 137 | 34 | 33% |

Informativeness belongs to the item (a seed's ticket) more than to its template: re-weighting templates alone saves
13%. Choosing seeds by their informative density, or drawing only the most informative templates, saves about a
third. Even then, detecting a 5-point difference needs well over 100 paired runs, so arm comparisons below about 10
points should not be claimed from 30 seeds. The eval-stats reanalysis reached the same conclusion from the other
direction (minimum detectable effect about 7 points at 30 seeds).

## Limits

- **Respondents are DeepSeek Flash arms only.** Item parameters from one model family may not rank items the same
  way for others. `PLAN.md` adds Qwen and DeepSeek Pro respondents.
- **Process reward is rental and reactor only.** The other families pay the outcome only.
- **No model has been trained against these environments yet.** The SFT export (`aa941e2`) is the first step towards
  that loop.

## Sources

- Gymnasium (Towers et al. 2024), the `Env` API: https://gymnasium.farama.org
- tau-bench (Yao et al. 2024), reward from the final database state, and pass^k: https://arxiv.org/abs/2406.12045
- "Let's Verify Step by Step" (Lightman et al. 2023), process supervision: https://arxiv.org/abs/2305.20050
- Ng, Harada and Russell 1999, policy invariance under reward shaping (ICML)
- tinyBenchmarks (Maia Polo et al. 2024): https://arxiv.org/abs/2402.14992
- Anthropic, "Demystifying evals for AI agents" (reference solutions, passable tasks):
  https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents
