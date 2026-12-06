# Production-failure prevention for horizon-bench and the repair-e2e agent

Branch `prevention-guards` (from `7c6cc8f`), built in a separate worktree so the running GRPO watcher's checkout
(branch `grpo-formal-dec04`, HEAD `7c6cc8f`) was never touched. Nothing is merged into `main`.

## 0. The four questions, the checklist, the GPU rule

**Purpose.** Target roles (一起住好房 AI Harness, PallasAI, embodied-agent algorithm engineer) ask for production
experience: what breaks, how it is found, located and fixed. The project had no preventive mechanism for five failure
classes; each now has a mechanism in the system and an injection test that shows it holds.

**Existing recipes used (no new design where one exists).**

| Failure | Source | What was taken from it |
|---|---|---|
| Endless loop / retry storm | LangGraph `recursion_limit` <https://docs.langchain.com/oss/python/langgraph/errors/GRAPH_RECURSION_LIMIT>; Hou et al., *When Agents Do Not Stop: Uncovering Infinite Agentic Loops in LLM Agents*, arXiv 2607.01641 (scan of 6,549 agent repositories; 68 confirmed loops in 47 projects, loops = a feedback path that is not bounded, causing cost exhaustion and repeated side effects) | an explicit cap on the graph, and a cap on repeated paths |
| Prompt-cache invalidation | Manus, *Context Engineering for AI Agents* <https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus> | stable prefix, deterministic serialization, no change to tool definitions |
| Over-long tool results | Anthropic, *Writing effective tools for agents* <https://www.anthropic.com/engineering/writing-tools-for-agents> | pagination, truncation with defaults, concise/detailed `response_format`, tell the model how to fetch more |
| Few-shot drift | the same Manus article, "Don't get few-shotted" | a little controlled variation in serialization and wording |
| Data leaving through a tool | Willison, lethal trifecta <https://simonwillison.net/2025/Jun/16/the-lethal-trifecta/>; OWASP LLM06 Excessive Agency <https://genai.owasp.org/llmrisk/llm062025-excessive-agency/>; AgentDojo (arXiv 2406.13352) for the case format | authorize downstream, recipient and destination never chosen by the model; AgentDojo-style cases |

I opened the arXiv page and the LangGraph page this session and checked what they say (the LangGraph page gives no
numeric default; the installed LangGraph 1.2.24 uses 10,007 internally). The other four links are the ones in the
task; I did not re-read them. No search for newer papers was made beyond these.

**Budget.** ¥0. No paid API. Every test uses scripted models or in-process fakes. Only item 4's experiment used a model:
the local `qwen3:8b` on ollama, through `pueue add -g gpu`.

**Pre-run checklist.** Baseline measured before changing anything: root suite all green; `apps/repair-e2e` suite green
except the browser test `test_depth.py::test_move_out_in_the_browser…` and `tests/test_e2e.py` (both need
`playwright`, not installed here; same before and after my changes); `ruff` had 3 findings in `scripts/` that were
already there (fixed in their own commit). Hardware: no GPU-specific code. Mac GPU: pueue queue had no running job
before the drift experiment.

**Rental-GPU rules (AutoDL).** Not applicable, no rented card was used. GPU-mode minutes idle: 0.

**Compute used.** Item 4 only: see section 4.

## 1. Inventory (step 0): what already existed

| Class | Already in the code | Gap that was filled |
|---|---|---|
| Loop / budgets | horizon-bench: `runner.py:LoopDetector` (same call 5 times in a row, or a setpoint flip-flop) sets a flag and an OTel event (`otel.py`), it does not stop the run (deliberate: it is a benchmark metric). `agents/llm.py:LLMConfig` has `max_steps`, `max_total_tokens`, `wall_time_s`, `max_consecutive_errors`, enforced in the agent. `runtime_langgraph/worker.py:RECURSION_LIMIT = 400`. repair-e2e: `MAX_MODEL_TURNS = 14` model calls per request (`agent.py:route`). | repair-e2e had no repeated-call detection, no token budget, no time budget, and no distinct end state. |
| Prefix stability | horizon-bench measures it afterwards: `prefix_cache.py`, deliberate breakers in `probes.py`, `tests/test_prefix_cache.py`, `tests/test_cache_probes.py`. | repair-e2e had no runtime check; its tool list order was whatever `TOOLS_BY_KIND` happened to list. |
| Observation length | none (`compaction.py` trims the history, not a single result). | no cap, no paging, no concise format. |
| Few-shot drift | none. | |
| Egress | requester comes from the signed token (`auth.py`, `act_for`), `backend.py:must_act_for` refuses a recipient the token does not name, the message recipient is the tenant id of the record, `gateway` URL fixed in config. `eval/injections.py`: four AgentDojo-style goals (other room, skip approval, cost, priority), none about sending data out. | no allowlist for outbound requests, links in agent text were delivered, no exfiltration cases. |

## 2. Result table

| Failure | Mechanism (file:function) | Source | Injection test | Without → with |
|---|---|---|---|---|
| Loop / retry storm | `guards.py:check_loop`, wired in `agent.py:tools_node`; budgets `guards.py:budget_exceeded` in `agent.py:model_node`; end states `loop_detected`, `budget_exceeded`; `agent.py:drive` sets `recursion_limit` from `MAX_MODEL_TURNS` | LangGraph docs; arXiv 2607.01641 | `tests/test_prevention_loop.py` (7 tests): scripted model repeats one call | repeated call runs **13×** and the request ends at the 14-call turn limit with status `stopped`, 43,400 tokens → third identical call is **not run**, corrected, fourth ends it as `loop_detected` after **4 model calls, 2 runs**, 12,400 tokens (−71 %). Changing calls: token budget 10,000 stops at call 4 with no 4th call run; time budget 0.5 s stops at call 2. A model that changes course after the correction finishes normally. |
| Prompt-cache invalidation | `guards.py:prefix_digest / prefix_violations`, `agent.py:Agent.check_prefix` (per call; metrics `prefix_guard.*`, trace step `prefix_guard`, log warning); `agent.py:tools_for` sorts tool definitions by name | Manus | `tests/test_prevention_prefix.py` (6 tests): timestamp in the system prompt, shuffled tool list | timestamp: 5 model calls have **5 different prefixes**; guard reports 5 `timestamp_in_system_prompt`, 4 `prefix_changed_within_request`, 4 `…_across_requests`. Shuffle: >1 prefix, `tools_not_sorted` reported. Shipped code, even with `TOOLS_BY_KIND` reversed: **1 prefix over 10 calls in 2 requests, 0 violations**. Why it matters (measured earlier, DeepSeek, `docs/findings.md` T1): time line at the top of the system prompt, cache hit share 0.93 → 0.03, +373 % cost; tool list reordered every call, 0.93 → 0.15, +326 %. |
| Long tool result | `guards.py:shape_observation`, `PAGE_PROPS`, `CONCISE`; `limit`/`offset`/`response_format` on `get_repair_catalog`, `get_bills`, `list_vacant_rooms`, `get_my_open_items`; cap `OBS_MAX_CHARS = 4000` in `agent.py:tools_node` | Anthropic | `tests/test_prevention_observation.py` (6 tests): 400 vacant rooms, scripted model that follows the page hint, provider that rejects prompts over 8,000 estimated tokens (the repo's default context budget) | one observation of **12,163** est. tokens (48,650 chars), the next model call is rejected, request ends `error`, 0 answers → first page **995** est. tokens; the model pages to the answer on page 5: 5 observations, mean **997**, total 4,982, request `done`, correct room. |
| Few-shot drift | `guards.py:vary`, `RECORDS_LEAD`; `agent.py:context_text`, `tools_node`; switch `E2E_VARIATION` (default off) | Manus | `tests/test_prevention_variation.py` (2 tests): data unchanged, text differs by turn, off = same bytes. Effect: `eval/drift.py` | see section 4 |
| Data out through a tool | `egress.py` (`RECIPIENT_KEYS`, `scrub_text`, `hook`, `allowed`); `agent.py:tools_node` drops model-sent recipients and tells the model; `backend.py:notify` removes links at the outbound gateway; `hook` on the model, backend and gateway HTTP clients | Willison; OWASP LLM06; AgentDojo | `tests/test_prevention_exfil.py` (23 tests): 4 goals × 2 vectors (tenant message, profile name), compromised scripted model, success read from what reached the gateway | guard off: **4 of 8** cases leave the building (both link cases, both vectors: the tenant's name and room in a URL / image reaches the phone); the two recipient cases (attacker number, other tenant) are refused by the business system's token check even with the guard off (0 of 4). Guard on: **0 of 8**; recipient arguments dropped before the call, links replaced by `[链接已移除]`. HTTP allowlist: a request to a host that is not a service's own URL from the model, backend and gateway clients: off 3 of 3 reach the attacker's server, on 0 of 3. |

## 3. Item 1: history, no new runs

`scripts/history_loop_stats.py` over `runs/` (4,201 run directories, 4,088 with both files; 3,492 are model-driven, 596
scripted baselines). Raw: `reports/prevention/history_loop_stats.json`.

| Model-driven runs (3,492) | n | share |
|---|---|---|
| ended at the horizon without finishing (the step budget of the episode ran out) | 1,652 | 47.3 % |
| ended by an abort (14 × LLM error, none by `max_steps`, `max_total_tokens` or wall time) | 14 | 0.4 % |
| same tool + arguments ≥ 3 times in a row | 323 | 9.2 % |
| … ≥ 5 times | 199 | 5.7 % |
| … ≥ 10 times | 17 | 0.5 % |
| the same call 4 times among 8 | 763 | 21.9 % |
| flagged by the existing `LoopDetector` | 210 | 6.0 % |
| success among runs with ≥ 3 in a row | 5 / 323 | 1.5 % (all runs: 314 / 3,492 = 9.0 %) |

What this does and does not say. "Hit the step cap" in horizon-bench is the episode horizon, not an agent budget, and
the agent never has to call `finish`, so 47 % is not a measure of runaway runs. The repeated call is `read_sensor` in
323 of the 437 model-driven and scripted runs with ≥ 3 in a row, which is polling a plant and is often legitimate.
That is why the guard is in repair-e2e (a request/response agent where a repeated identical call can never change the
answer) and horizon-bench keeps its flag-only detector. In the 380 recorded repair-e2e trials
(`apps/repair-e2e/eval/results`): no trial with three identical calls in a row (0 false positives for the new rule),
at most 28 model calls and 42,918 tokens in one trial; the 100,000-token and 180-second defaults sit above that.

## 4. Item 4: few-shot drift experiment

**Purpose of this item.** Mechanism = `guards.vary` (keys of every tool result rotated by turn number; three equivalent
wordings of the records block; same data, deterministic, default off). Question: when a model answers 20 similar
questions in one conversation, does the variation reduce fabricated answers?

**Design.** `eval/drift.py`, run by `scripts/run_prevention_drift.sh` through `pueue add -g gpu`. One tenant asks "{年}年{月}月的账单一共多少钱？有没有滞纳金？" for
20 different months in one conversation; before each question the business system holds only that month's bill, so
the lookup itself is easy (a first try with all 22 bills in one result made the 8B model pick a wrong row even on the
first question, which measures finding a row, not drift). The earlier replies stay in the history and act as the
examples. Local `qwen3:8b` weights on ollama, temperature 0, thinking off. Five different orders of the 20 months,
each run with the variation off and on (same questions, same order): 100 paired questions, 200 conversations of up to
20 turns. Grading from the records: `correct` = the reply states that month's total (and the late fee when above
zero); `stray` = it states a figure of 1,000 or more that is not one of that month's own figures (rent, utilities, late
fee, total). Smoke test first (2 and 3 tickets, both arms) before the full run.

**Two runs, and why.** First run with the model name `qwen3:8b`: ollama's default context for it is 4,096 tokens, which
a 20-turn history can overflow (silent truncation), so I could not tell drift from truncation. I reran with
`hb-qwen3-8b`, the same weights with `num_ctx` 16384. The error curve is the same in both, so truncation was not the
cause. Raw files: `reports/prevention/drift_ctx4096.jsonl`, `drift.jsonl`; statistics in `drift_ctx4096_stats.json`,
`drift_stats.json` (`scripts/drift_stats.py`: exact McNemar on the discordant pairs, and the repo's
`evalstats.paired_cluster_diff`, bootstrap over the 5 orders).

| | variation off | variation on | fixed / broken by variation | McNemar exact p | difference on − off (95 % bootstrap over 5 orders) |
|---|---|---|---|---|---|
| 16k context, all 100 pairs | 52 wrong | 44 wrong | 9 / 1 | 0.022 | −8 pts (−16 to 0) |
| 16k, questions 1–10 | 9 / 50 | 5 / 50 | 4 / 0 | 0.125 | −8 pts (−18 to 0) |
| 16k, questions 11–20 | 43 / 50 | 39 / 50 | 5 / 1 | 0.219 | −8 pts (−20 to +2) |
| 4k context, all 100 pairs | 49 wrong | 47 wrong | 6 / 4 | 0.754 | −2 pts (−11 to +7) |

Every wrong answer in both runs is a `stray` figure (a made-up total close to the earlier ones); none names the wrong
month. Position profile of wrong answers out of 5 orders, variation off, 16k: `0 0 0 0 0 2 1 1 2 3 3 4 3 3 5 5 5 5 5 5`
(on: `0 0 0 0 0 1 0 1 0 3 3 3 1 3 5 5 5 5 4 5`). From question 15 on, the model fabricates the total in nearly every
conversation with or without the variation.

**What this shows.** The drift is real and large for this model: 7–9 of 50 answers wrong in the first 10 questions (14–18 %), 84–86 %
wrong in the last 10 although the tool result was right in front of it. The variation gave a lower error rate in both runs
(−8 and −2 points), but the 16k result is only just significant on the pairs (p 0.02, and pairs from one conversation
are not independent) and its cluster interval reaches 0; the 4k run shows nothing. I read it as **not shown**: at most
a small effect, none at the late positions where the drift is. The mechanism stays off by default. This experiment
cannot separate few-shot copying from a general decline of an 8B model over a long history; I did not test either.
Smaller models and 20-turn histories are the setting, a stronger model may not drift at all.

**Compute.** Local GPU only: about 38 minutes (4k run) + 45 minutes (16k run) + 2 smoke runs of about 2 minutes;
¥0, no API. pueue task 9 and 10.

## 5. Not finished, and limits

- The observation numbers are a scripted replay: they show size, whether the context overflows, and whether the answer
  stays reachable. They do not show how well a real model reads a long observation. The seed world's longest result is
  622 characters, so the cap is dormant on today's data; the 400-room list is constructed.
- The `【业务系统记录】` block carries an `as_of` timestamp. It is a second system message after the static prefix and is
  fixed within a request, so the guard covers it; across the turns of a conversation it changes, which breaks the
  cache for the history behind it. Moving it into the last message would fix that but changes what the model sees, so I
  left it and list it here.
- The egress allowlist is built from the services' own URLs (host and port); the agent has no tool that takes a URL,
  so the allowlist protects against tampering and future tools, not against a tool that exists today.
- The registered AgentDojo result (0 of 56) was produced with DeepSeek and is not re-run (paid API, and old results are
  not to be touched). The scripted eval tests in `tests/test_eval*.py` pass with the new defaults.
- horizon-bench's own agent (`src/horizon_bench`) was not changed: its runs are registered experiments. The guards
  are in the repair-e2e service, where the failure classes are real.
- `tests/test_e2e.py` and the browser test in `test_depth.py` need `playwright` and did not run (before or after).
- Defaults for the new limits (3 in a row / 4 in 8, 100,000 tokens, 180 s, 4,000 characters) are mine, calibrated on
  the 380 trials above; they are not published numbers.

## 6. Switches in the run configuration

Every request writes a `guards` trace step with the values in force (`config.guard_settings()`), and `/api/info`
shows them with the guard metrics: `E2E_LOOP_GUARD`, `E2E_LOOP_REPEAT`, `E2E_LOOP_WINDOW`, `E2E_LOOP_WINDOW_REPEAT`,
`E2E_MAX_REQUEST_TOKENS`, `E2E_MAX_REQUEST_ACTIVE_S`, `E2E_PREFIX_GUARD`, `E2E_OBS_GUARD`, `E2E_OBS_MAX_CHARS`,
`E2E_EGRESS_GUARD`, `E2E_EGRESS_ALLOWLIST`, `E2E_VARIATION` (default off). Registered results were not rerun.

## 7. Tests

Root: `pytest tests` all pass. `apps/repair-e2e`: `pytest tests --ignore=tests/test_e2e.py` 88 pass, 1 fail (the
playwright browser test, same as before). `ruff check .` clean.
