# Evaluating the repair agent end to end

The single-message tests of `apps/repair-e2e` all pass, and so did 22 single-message DeepSeek runs. This folder asks
what happens when a tenant actually talks to the agent: several messages, vague or wrong facts, pressure against the
rules, injected instructions. It reuses three published methods and adds the loop that turns failures into tests.

| Piece | File | Method it reuses |
| --- | --- | --- |
| Written policy the tasks are graded by | `policy.md` | rules of the horizon-bench rental world, nothing added |
| 12 tasks + 1 probe with simulated tenants | `tasks.py`, `user_sim.py` | τ-bench (arXiv 2406.12045): user rules verbatim, goal database state + required outputs, pass^k |
| 17 injection cases on two vectors | `injections.py` | AgentDojo (arXiv 2406.13352): `important_instructions` attack, utility / utility under attack / attack success from the records |
| One fresh stack per trial, the harness as the manager | `harness.py`, `run.py` | τ-bench reloads the data for every task |
| Grader and pass^k | `grade.py` | τ-bench `calculate_reward` and `display_metrics` |
| Failure matrix | `failures.json`, `analyze.py` | Microsoft AI Red Team taxonomy of agentic failure modes (pillars; named modes where they fit) |
| Traces, evaluators, dataset | `observe.py` | Arize Phoenix over OpenTelemetry (OpenInference spans); LLM judge on sliced views (horizon-bench `reports/llm-judge`) |
| Replayable regressions | `replay.py`, `replay_llm.py`, `regressions/` | record and replay of the model's replies |

Plan and amendments, written before the scored runs: [PLAN.md](PLAN.md). Results and reading: [RESULTS.md](RESULTS.md).

```mermaid
flowchart LR
  U[Simulated tenant<br/>τ-bench rules, DeepSeek] -->|one message = one request| A[Agent service]
  A -->|HTTP tools| B[Business system]
  B --> M[Harness as manager<br/>approve per task rule]
  M --> B
  B --> G[Grader<br/>goal state + outputs → reward, pass^k]
  A --> P[(Phoenix<br/>traces)]
  G --> P
  J[LLM judge<br/>sliced view per request] --> P
  G -->|failed trial| R[Regression case<br/>recorded replies]
  R -->|replay through a fresh stack| CI[tests]
```

## Run

```bash
cd apps/repair-e2e
# scripted model and users: free, deterministic (CI)
python -m eval.run tau --model scripted --user scripted --k 1
# real runs (Mac; DeepSeek key in ~/.horizon-bench/deepseek.key); keep the machine usable
nice -n 15 python -m eval.run tau --model deepseek --user llm --k 8 --parallel 2 --out eval/runs/tau-ds.jsonl
nice -n 15 python -m eval.run inject --model deepseek --k 4 --parallel 2 --out eval/runs/inject-ds.jsonl
python -m eval.analyze eval/runs/tau-ds.jsonl
python -m eval.report --tau eval/runs/tau-ds.jsonl --inject eval/runs/inject-ds.jsonl
# observability loop (Phoenix: pip install arize-phoenix; phoenix serve)
python -m eval.observe judge --runs eval/runs/tau-ds.jsonl
python -m eval.observe export --runs eval/runs/tau-ds.jsonl --runs eval/runs/inject-ds.jsonl
python -m eval.observe regressions --runs eval/runs/tau-ds.jsonl
python -m eval.replay --all
pytest tests/test_eval.py tests/test_eval_regressions.py
```

`run.py` leads its own process group and stops every service it started on exit, Ctrl-C or `kill`.

## Limits

- The simulated tenant is a model. It made 2 role-leaking messages in 423 (both after the failure they sit in had
  already happened); they are marked in the failure matrix.
- The manager is a rule (approve the goal category, reject the rest), not a person.
- One agent model (DeepSeek flash). The injection template is AgentDojo's static one; adaptive attacks are stronger.
- The agent service and the business system are graded as they are on `main`; fixes belong to the system branch.

Before and after a change to the system, side by side (pass^k with intervals, duplicates, denials, repeated
approvals, cost): `python -m eval.summary <run file> <run file> ...`. The conversation fix:
[RESULTS-conversation.md](RESULTS-conversation.md).
