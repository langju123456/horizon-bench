# T16 round four: is the rest of the gap how long a program runs blind? (committed before any run)

**Why**: round three (schema-vs-json.md, schema-vs-preempt.md). With preemption and typed arguments, code actions
call `finish` level with JSON (7 vs 10/30, p = 0.58) at about 15 % lower cost, but alarms are acknowledged late more
often (late-alarm share 0.33 against 0.15, +0.18 [+0.06, +0.29]). Two readings:

- *Open loop.* A program's calls are chosen before their results are seen. Code runs drive 4.1 plant steps per
  model call against JSON's 2.95 (+1.14 [+0.95, +1.33]); every extra step in a program is a step the model is not
  looking. Preemption stops a program only on a discrete event (a harness notice, a new alarm id), not on drift.
- *Format fit.* Writing a program costs the model attention that a tool call does not, whatever its length. A
  BFCL study of programmatic tool calling found the effect depends on the model (arXiv 2608.06370, unverified
  preprint: 11 of 14 models no worse with code, two GPT-4 models much worse), and Anthropic's own documentation
  lists "strictly sequential workflows where each call depends on reasoning over the previous result" as a weak fit.

Typed arguments did not make programs longer (steps per call 3.98 -> 4.09, [-0.18, +0.37]), so round three's own
change is not the cause. The literature on closed-loop code policies points at the first reading: re-planning every
50 steps against one open-loop program, 35.1 % against 3.5 % (arXiv 2608.16978, unverified preprint).

**Change**: `--code-max-calls K` (`LLMConfig.code_max_calls`): a program is stopped after K tool calls (the
default stays 10); the function list says "At most K function calls per program". Nothing else changes.

**Arms** (Flash, thinking disabled, horizon 60, `tool_hint,deadline`, eval seeds 150-179, the seeds of rounds
one to three):

| cell | action format | why |
|---|---|---|
| `dsa-json` | JSON tool calls | fresh repeat of `ds-flash-full-180` |
| `dsa-code-k10` | code, preempt, typed list, K = 10 | fresh repeat of `ds-flash-code-preempt-schema-180` |
| `dsa-code-k3` | the same, K = 3 | about JSON's steps per model call |
| `dsa-code-k1` | the same, K = 1 | one plant step per model call: no open loop at all |

**Judged**: each K arm against `dsa-code-k10` and against `dsa-json`, paired by seed. Exact McNemar on called
finish, report correct and kept control; paired bootstrap (10,000) on late-alarm share, time in band, steps per
model call, tokens and cost.

**Predictions**: late-alarm share falls as K falls (K = 10 about 0.33, K = 3 near JSON's 0.15, K = 1 at or below
it); kept control and time in band rise the same way; cost per run rises as K falls (more model calls, a longer
history per call). If K = 1 is still clearly worse than JSON on late alarms or kept control, the remaining gap is
the format, not the open loop, and code actions should be kept for work that does not change while it runs (the
quant backtests, T19).

**Cost**: about $0.006 per run for JSON and K = 10; K = 1 makes one model call per step, so up to about $0.01. Four
cells about $1; cap $10 over every `dsa-*` batch (`scripts/mac_a_line.sh`, group `code4`).
