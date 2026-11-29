# T17 report memory: five ways to help the agent remember its shift (committed before any run)

**Why**: across T10-T11, correct reports stayed near half of the submitted ones. In three cells, 64 of the 65
events missing from submitted reports had their alarm in a tool result the agent had received: it saw the
evidence and did not write it down or look it up. This is a memory and retrieval problem over the agent's own
history, the same family as agentic RAG.

**Arms** (`src/horizon_bench/env/reactor_memory.py`), each a reactor variant on top of the same base:

| cell | variants added | what it is |
|---|---|---|
| `ds-mem-base` | none | the base |
| `ds-mem-notes` | `mem_notes` | structured note-taking: `record_event` / `list_events`, kept across resets |
| `ds-mem-search` | `mem_search` | retrieval over its own history: `search_history(query)` over every plant tool result |
| `ds-mem-check` | `mem_check` | decomposition at report time: the first finish is held back once, check the four types one by one |
| `ds-mem-cite` | `mem_cite` | citation and verification: each event names `evidence_step`; unsupported reports go back, at most twice |
| `ds-mem-ledger` | `mem_ledger` | the harness keeps the ledger from alarms the agent has seen and shows it (upper reference) |
| `ds-mem-all` | `mem_notes,mem_search,mem_check,mem_cite` | the four model-side ways together (no ledger) |

**Base**: DeepSeek Flash, thinking disabled, horizon 60, rich tools, `tool_hint` + `deadline`, profile
`ablation:budget` (`step_budget_notice` only, T11 round 3), so that nearly every run submits a report.

**Seeds**: eval seed indices 180-209, never run before.

**Judged**, each arm against `ds-mem-base`, paired by seed: exact McNemar (p < 0.05) for report correct (main
outcome), called finish, no invented events, kept control; paired bootstrap for cost, tokens, steps. Also counted
per arm over submitted reports: missed events (with their alarm seen or not), invented events, events at a wrong
step. The bar this is measured against: report correct 28/30 or better.

Expected cost about $1.3 (210 runs).
