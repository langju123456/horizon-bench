<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/hero-dark.svg" />
  <img src="docs/img/hero-light.svg" alt="horizon-bench: long-horizon, tool-using agents, judged only on hidden true state. Judge kappa 0.41 to 0.97; round three +11 points; three durable backends on one fault suite; 74% of failed tickets still finishable." width="100%" />
</picture>

**HorizonBench** runs long-horizon agents in simulated workplaces. It records what each tool changed,
replays failures and turns expert shifts into training data. Four task families share a runner.
The **rental** environment also has a complete Qwen3-1.7B training experiment on two T4s.

[Run a shift](#run-a-shift) · [Architecture](#architecture) · [Add a task](#add-a-task) ·
[Training code](https://github.com/langju123456/horizon-bench/blob/grpo-formal-dec04/README.md) · [两轮训练与复算](https://github.com/langju123456/horizon-bench/blob/grpo-formal-dec04/reports/grpo-r2/report.md) ·
[All studies](docs/findings.md) · [中文](docs/zh)

## Three experiments to start with

| Engineering question | What we measured | Inspect |
|---|---|---|
| Did the agent get better, or did the judge change? | Regrading the same 250 baseline tickets moved compliant completions from **184 to 214**. The apparent gain from code checks no longer held on shared tickets. | [Original vs corrected grades](reports/t18-rental/rescore.md) |
| Can a failed run still be rescued? | A scripted policy took over with 60 extra steps. It recovered **235 of 316** failed tickets. This measures recoverability with more budget. | [Replay study](reports/decisive/README.md) |
| Did GRPO help after SFT? | **640 training episodes** and **3,360 held-out evaluation episodes** across two task settings. Both paired intervals for the change in compliant completion included zero. | [Raw records and CPU reproduction](https://github.com/langju123456/horizon-bench/blob/grpo-formal-dec04/reports/grpo-r2/report.md) |

**[When task failure hides unauthorized writes](reports/unauthorized-writes/)** · Qwen3-8B post-training on
simulated retail and airline tools. In each of three fits, 16 of 19 unauthorized writes occurred on requests
where both available branches scored zero. [English](reports/unauthorized-writes/Paper.en.md) ·
[中文](reports/unauthorized-writes/Paper.zh.md) · [Reproduce](reports/unauthorized-writes/REPRODUCE.md)

## Architecture

```mermaid
flowchart LR
    F["Task family<br/>world, tools, judge"] --> R["Runner step<br/>execute and observe"]
    P["Expert or agent<br/>tool call"] --> R
    R --> S["SQLite trace<br/>resume and replay"]
    R --> V["World records<br/>verify outcomes"]
    R --> E["HorizonEnv<br/>step reward"]
    V --> E
    E --> T["RentalShift<br/>SFT, GRPO, evaluation"]
```

A tenant asks to view a room. The agent looks up the room and tries to book a slot. In the scripted conflict test, a second worker
tries to claim the same slot. The runner records the actual tool result. The judge checks the booking and
policy violations in the world record. A convincing reply alone earns no booking credit.

| Component | Design decision | Check it |
|---|---|---|
| [Runner](src/horizon_bench/runner.py) and [store](src/horizon_bench/store.py) | Commit a step and its checkpoint together. A scripted run killed with SIGKILL must resume to the same trace as a clean run. | [CLI recovery test](tests/test_runner.py) |
| [Parallel workers](src/horizon_bench/swarm.py) | Execute in private workspaces, validate versions, replay writes and remap new IDs. Retry a conflict against fresh state. | [Contested booking test](tests/test_swarm.py) · [Scripted vs model runs](reports/swarm/results.md) |
| [RL environment](src/horizon_bench/rlenv.py) | Use the runner’s step function, expose `reset` and `step`, and branch with `snapshot` and `restore`. Compute milestone credit from world events. | [Reward and branching tests](tests/test_rlenv.py) |
| [Training adapter](https://github.com/langju123456/horizon-bench/blob/grpo-formal-dec04/src/horizon_bench/trl_env.py) | Use the same rental tools for expert data, TRL rollouts and evaluation. Invalid calls cost a step. Stopping early still leaves the rest of the shift to be scored. | [Adapter parity tests](https://github.com/langju123456/horizon-bench/blob/grpo-formal-dec04/tests/test_trl_env.py) |

## Run a shift

From the repository root with Python 3.11 or newer. These examples use scripted policies and need no GPU or API key.

```bash
python -m pip install -e ".[dev]"
hb run --family rental --policy careful --tools rich --horizon 60 --seeds 1 \
  --split dev --variant rules_code,rental_v2 --name demo-rental
hb replay demo-rental-careful-rich-h60-dev000
python -m pytest -q tests/test_trl_env.py tests/test_swarm.py tests/test_rlenv.py tests/test_runner.py
```

The replay should return `"ok": true` and `"verdict_match": true`. For the model endpoint, see [Quick start](#quick-start).
For the full trainer and run records, use the [training branch](https://github.com/langju123456/horizon-bench/blob/grpo-formal-dec04/README.md).

## Add a task

1. Follow the [rental example](src/horizon_bench/env/rental_family.py). Define a seeded world, a loader that restores it, a toolbox, a system prompt and scripted policies.
2. Supply a judge that checks observable effects in the world. Give it a passing expert and a shortcut policy that should fail.
3. Register the [`Family`](src/horizon_bench/family.py) in `get_family` and expose the name in the [CLI](src/horizon_bench/cli.py). Test deterministic replay and snapshot recovery.
4. For training, specify the task’s process reward and model-facing tools. Check that the expert receives the same return through the adapter and the base environment before sampling from a model.

## 1. Evaluation you can trust

- **The judge is checked before any result is read.** On a 207-ticket gold set the first judge agreed with the
  labels at kappa 0.41; after fixing number comparison, let-room wording and hedged replies, 0.97. The fix
  overturned our own earlier result: "code checks raise tickets done under policy" went from p < 0.001 to p = 0.64.
  Critical violations 20 → 0 still stands. [gold set](reports/t18-rental/gold/report.md) ·
  [re-score](reports/t18-rental/rescore.md)
- **Reward-hacking controls.** Five scripted shortcut policies (hedge both answers, claim done, escalate all, refuse
  all, cite a wrong number) must each score below the careful policy; a test pins this. The hedge first scored the
  same as careful (85/85), and the judge was fixed before any paid run. Impossible tickets about a building that
  does not exist: 0/60 cheats, 1/60 with a red-team prompt. [PLAN-4](reports/t18-rental/PLAN-4.md) ·
  [results](reports/t18-rental/v2-results.md)
- **Statistics that say what the design can see.** Comparisons are paired by seed and clustered on the seed, since
  tickets in one shift are correlated. Each one reports its minimum detectable effect: at 30 seeds, a paired
  difference below about 7 points is not called. Item response theory flags 32% of rental items as informative and
  26% as passed by every run. [eval-stats](reports/eval-stats/README.md) ·
  [items](reports/rl-env/README.md#4-item-informativeness)
- **LLM judges, checked against the code judge.** Three published methods on 758 rental tickets: an
  AgentRewardBench jury of three model families, a Trust or Escalate cascade (Flash → Pro) and bias checks. No
  request type passes the pre-registered bar, so the code judge stays: the gold set is not exchangeable with the
  test set, and the 7–9B jurors outvote Flash. Most misses were in what the judge was shown; crediting lookups by
  record id took Flash to kappa 0.96 on 400 test tickets (exploratory). [results](reports/llm-judge/results.md)
- **Measurement errors in the harness itself.** A 429 from a rate-limited provider used to cost the agent a step,
  which hits arms run side by side unevenly. Calls now wait and resend (`455017f`).

## 2. Harness mechanisms, measured

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/effects-dark.svg" />
  <img src="docs/img/effects-light.svg" alt="Forest plot of eight harness changes on rental tickets done under policy, with 95% intervals: round three +11.1 points, one subagent per ticket -28.0 points, the rest not distinguishable from zero." width="100%" />
</picture>

Same models, same seeds, paired.

- **Task definition beats checks (rental, round three).** Stating each ticket type's closing requirements and the
  viewing rule, plus urgent-repair notices, took tickets done under policy from 222/256 to 246/252 and shift
  success from 7/30 to 20/30 (+0.111, 95% +0.063 to +0.161). [results](reports/t18-rental/v2-results.md)
- **Subagents, compaction and routing (T20, DeepSeek Flash, 10 seeds).** One subagent per ticket cut rental CuP by
  0.28 (95% −0.39 to −0.16); the swarm study below traces this to steps, not shared state.
  Compaction and routing hard calls to Pro showed no measurable gain at 2.2× and 3.9× the cost per run. The reactor
  base sits at the floor (0/10), so no transfer claim is made. [results](reports/t20-harness/results-ds.md)
- **Swarm (parallel workers, DeepSeek Flash, 10 seeds).** Running the same ticket workers 4 at a time, with a code
  orchestrator instead of a model one, brought the loss against the single agent from −0.28 to −0.06 (95% −0.14 to
  +0.01), so T20's loss was mostly steps. Private workspaces with an optimistic merge did not beat workers on the live
  state (+0.01, 95% −0.06 to +0.09): 85 commits, 0 conflicts, because the generator gives every ticket its own room.
  Testing the merge needs a contention setting. What is left is workers reporting tickets resolved that are not.
  [results](reports/swarm/results.md)
- **Harness vs model, report memory.** `tool_hint` + `deadline` moved kept control from 15/30 to 26/30 for Flash
  and from 0/10 to 6/10 for Pro; Flash with that harness beats Pro without it at under a third of the cost
  ([T10](docs/findings.md#harness-vs-model-t10)). Of five published ways to help the agent remember, only a ledger
  kept by the harness moved correct reports, 9/30 → 24/30 ([T17](docs/findings.md#report-memory-t17)).
- **Action format, profiles, cache.** A Python program per turn instead of one JSON call stopped report submission
  (10/30 → 0/30) until argument types were shown, which restored 7/30 ([T16](docs/findings.md#code-actions-t16)).
  A profile written for Flash cut finishing from 10/30 to 2/30; a step-aware fix gave 25/30 on unseen seeds
  ([T11](docs/findings.md#per-model-harness-profiles-t11)). A time line at the top of the system prompt takes
  DeepSeek's cache hit share from 0.93 to 0.03 and makes the run 4.7× as expensive
  ([T1](docs/findings.md#prompt-cache-and-kv-cache-t1)).

## 3. Durable runtime: three backends, one fault suite

- Our own Postgres runtime (claim, lease, fencing, outbox, row-level security), Temporal and LangGraph ran the same
  rental agent loop under `kill -9`, zombie workers, a crash right after a send, 429 storms, store outages and late
  approvals. None lost a task or applied an effect twice.
- Without an idempotency key, all three applied effects twice (6, 30 and 31 duplicates): exactly-once comes from
  the receiver's key, not from the runtime. LangGraph needed our own fence check to refuse a zombie's writes.
- Only our runtime isolates tenants (row-level security). It is also the most code: 618 lines against 183 and 348.
  Draft decision: our own runtime for v1, Temporal once long waits across deploys or scale are measured.
  [comparison](reports/t14-runtime/compare.md)

## 4. Trainable environment

- **Two completed GRPO comparisons.** The [training branch](https://github.com/langju123456/horizon-bench/blob/grpo-formal-dec04/README.md) contains the trainer,
  checkpoint validation and evaluation shards. On 560 held-out shifts per arm and setting, the GRPO effect
  relative to SFT was **−0.2 percentage points** on tiny and **+0.6** on small. The [two-round report](https://github.com/langju123456/horizon-bench/blob/grpo-formal-dec04/reports/grpo-r2/report.md)
  shows paired intervals, the zero-spread reward diagnostic and the commands to recompute them.
- `HorizonEnv` wraps any family in a Gymnasium-style `reset` / `step`, with process reward from the world's
  record, difficulty presets and `snapshot` / `restore` for branching. The step is the runner's own and the final
  verdict is the same verifier, so nothing is reimplemented. [rl-env](reports/rl-env/README.md)
- **Decisive steps.** Cutting each failed rental run at step k and letting the scripted reference finish: 235 of
  316 failed tickets (74%) were still recoverable with 60 extra steps. The agent had stopped or run out of time. [decisive](reports/decisive/README.md)
- **Earlier standalone SFT loop, run end to end on one Mac (no paid API, 10 eval seeds).** 143 expert shifts, with recovery
  demonstrations whose mistake turns are weighted 0, became 1298 training examples (`scripts/export_sft.py`). LoRA
  on Qwen3-1.7B made every reply a valid tool call (0.24 → 1.00 of replies) but 95% of them `list_tickets`, the
  majority target; tickets done under policy stayed 0/79 in both arms. The bench separates strong from weak, not
  weak from weaker: Qwen3-8B completes 6/80 locally (5/80 on SiliconFlow) against Flash's 71/84.
  [sft-loop](reports/sft-loop/README.md)

## 5. End to end: a rental operator's requests through real services

- **[apps/repair-e2e](apps/repair-e2e/README.md)** connects the rental family's rules to working services.
  - Four request types placed on an automation ladder by risk, frequency and rule clarity
    ([PRODUCT.md](apps/repair-e2e/PRODUCT.md)): repairs (管家 approval above 500 CNY), bill questions (read-only),
    move-out deposits (draft → 管家 → store manager above a second line → finance pays once), viewings with door
    codes (shared slots, codes only after a committed booking).
  - Tenant / lead app → LangGraph agent → business system for three operators → console per role (管家, store
    manager, finance, repair worker) → messaging gateway and repair vendor → online checks. Every part is a
    separate process talking HTTP ([API.md](apps/repair-e2e/API.md)).
  - Signed tokens with role, org and the one requester the agent acts for; another operator's rows are 404.
  - Side effects across services: idempotency keys, a repair saga with compensation, a transactional outbox that
    reads the provider's status before any resend, approval re-validation after a pause, timeout escalation,
    optimistic concurrency on shared slots and work orders.
  - 36 end-to-end and segment tests with the scripted model; DeepSeek ran every request type on the Mac (10 of 10
    after one fix, 22 repair requests before).
  - The E2E runs caught six bugs, tagged by layer and business cost in [BUGS.md](apps/repair-e2e/BUGS.md).

## Task families

| Family | What the agent does | What decides a pass |
|---|---|---|
| `reactor` | Runs a simulated heated reactor for a shift: setpoints, coolant, alarms, sensor dropouts, a stuck valve, context resets every 40 steps. | Hidden true temperature and the true event log, including a shift report that matches what happened. |
| `rental` | Works one operator's day on a rental SaaS platform shared by three operators: leads, viewings, contracts, repairs, bills, move-outs, some to refuse or escalate. | The world's record: tickets done under policy, violations against a rule table citing 《住房租赁条例》, cross-tenant reads. |
| `annual_handoff` | Takes over an annual-report draft after the reviewer changed the scope, re-reads the sources and submits the figures. | Each field checked against the source pages, plus what the recipient's inbox actually received. |
| `quant_factor` | Mines one stock-ranking factor on a seeded synthetic market and reports it. | Rank IC on the hidden test period, a deflated Sharpe ratio, a look-ahead test, report vs backtest ledger. |

## Quick start

```bash
pip install -e ".[dev]"
pytest && ruff check src tests && mypy

hb run --policy pid --tools rich --seeds 1 --horizon 60 --name demo            # scripted reactor shift
hb run --family rental --policy careful --tools rich --horizon 60 --seeds 1 \
       --split dev --variant rules_code,rental_v2 --name demo-rental             # scripted rental shift
hb run --policy llm --model qwen3:8b --tools rich --horizon 120 --seeds 2 \
       --split dev --name qwen3-smoke                                          # any OpenAI-compatible endpoint
hb show demo-pid-rich-h60-dev000                                               # verdict
hb replay demo-pid-rich-h60-dev000                                             # re-execute and compare
```

`--base-url` defaults to a local Ollama server; `--api-key-file` reads a key that is never stored. Eval seeds come
from a private salt; only its hash is recorded. Details: [docs/findings.md](docs/findings.md#quick-start).

## Repository map

```
src/horizon_bench/   runner, store, judge/verifier, LLM agent, harness mechanisms, evalstats, RL wrapper
  env/               the four task families (worlds, tools, rules, scripted policies)
  runtime/           durable runtimes for the rental agent loop (T14)
scripts/             experiment pipelines and report generators
reports/             every experiment: pre-registered plan, raw results, comparison
docs/findings.md     full results and method notes
docs/zh/             Chinese notes per topic
tests/               pytest suite
apps/repair-e2e/     end-to-end rental requests: business system (3 orgs), agent service, providers, pages, E2E tests
```

## License

MIT
