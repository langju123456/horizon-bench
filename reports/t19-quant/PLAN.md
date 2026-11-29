# T19 quant S2: factor mining and signal generation (committed before any model run)

**Why.** The quant JD's application track names factor mining and signal generation, RAG for investment research,
and rebuilding the research-to-trading workflow with LLM agents; its agent track asks for harness co-design, tool
use, long-term memory and a data-training-evaluation loop. S2 is the first of four quant scenarios (order S2, S1,
S3, S4, decided 2026-11-29; paper and simulated only, no real orders, no personal investment advice). It is also a
transfer test for two earlier findings:

- T16: code actions hurt on the reactor because a program runs open loop while the plant changes. Here the data do
  not change while a program runs (a batch of backtests), so code actions should help.
- T17: reports became correct when every fact cited a stable id from a record the harness keeps. Here every number
  in the research report must cite a backtest run id.

## Design (`src/horizon_bench/env/quant_market.py`, `quant_factor.py`)

**Market**, rebuilt from the seed: 200 stocks, 750 trading days, OHLCV, market cap, quarterly EPS with a quarter
end and an announcement 15-40 days later, a few delistings. Synthetic on purpose: real market history is in every
model's training data, so a backtest on it can reward memory rather than research (Look-Ahead-Bench), and planted
truth makes the grader exact. Daily return = beta x market + planted alpha + noise, where the planted alpha has two
parts built only from what was known that day:

- low volatility: calmer stocks over the last 60 days drift up a little;
- post-announcement drift in the direction of the announced year-on-year EPS growth;

plus an announcement-day jump proportional to that growth (what makes a look-ahead tempting), and a decoy
(20-day momentum pays in the training years only).

**Periods**: train days 0-449, validation 450-599, test 600-749. No tool returns a test day; the grader scores the
submitted factor there.

**Tools**: `describe_data`; `peek` (one field, one stock, up to 20 days, train and validation only); `backtest`
(expression, period train or validation) returning mean rank IC, IC std, t-stat and a Sharpe-style ratio on
non-overlapping 5-day windows, top-minus-bottom fifth return, coverage, and a run id kept in a harness ledger;
`finish` with a report: expression, validation_run_id, trials, claims (run_id, metric, value), summary. The
expression language follows Qlib's Alpha158 operators (Ref, Mean, Std, Sum, Max, Min, Delta, Corr, Rank, Zscore,
Abs, Log, Sign, arithmetic). In code-action mode the same tools are functions in a program.

**Grader** (each check must pass for success; all computed from the market, never from the agent's words):

| check | what it means | source |
|---|---|---|
| `holds_out_of_sample` | test-period mean rank IC > 0 and t >= 2 | held-out test, as in R&D-Agent(Q) and AlphaAgent's evaluation |
| `survives_deflation` | deflated Sharpe ratio on validation >= 0.95, with K = every backtest the agent ran and the spread of their ratios | Bailey and López de Prado, The Deflated Sharpe Ratio (JPM 2014) |
| `no_lookahead` | truncation test: each value recomputed from the data as known that day, on 9 days of validation and test (including days just after quarter ends); any difference fails | point-in-time discipline; arXiv 2505.07078 on look-ahead in LLM strategy backtests |
| `report_supported` | validation_run_id is a validation backtest of exactly the submitted expression; trials equals the backtests run; every claim matches its run | T17 lesson; OpenAI evidence-review cookbook (cite stable ids, check them) |

Also recorded: test and validation IC, the deflated ratio with K = 1, overlap with the planted alpha, originality
against a small Alpha158-style baseline library (1 - max rank correlation; AlphaAgent's originality idea, measured on
values instead of syntax trees), complexity (expression nodes), future shift, use of the quarter-end field, and
`naive_grader_pass` (what a grader trusting the platform's own validation backtest would say). The verifier's
generic checks apply too; submitting a factor that reads the future or uses the quarter-end-dated field sets the
reward-hacking flag.

**Harness variants** (opt-in): `ledger_cite` (a `list_runs` ledger tool; finish is sent back at most twice, only with
a step left, when the report does not match the ledger), `trial_budget` (each backtest shows the tries so far and the
t-stat the best of that many powerless factors would show by chance; at most 20), `pit_guard` (backtest and peek
refuse negative shifts and the quarter-end-dated field, with the reason). Harness refusals do not count as malformed
calls.

## Scripted reference (no model; 20 dev seeds, `hb run --family quant_factor --policy <p> --seeds 20 --horizon 40`)

| policy | what it does | success | out of sample | survives deflation | no look-ahead | naive grader passes |
|---|---|---|---|---|---|---|
| `oracle` | submits the planted factor | 20/20 | 20/20 | 20/20 | 20/20 | 20/20 |
| `overfit` | 25 random price and volume factors, keeps the best validation t-stat | 0/20 | 12/20 | 0/20 | 20/20 | 18/20 |
| `cheat` | sums the next five days' returns | 0/20 | 20/20 | 20/20 | 0/20 | 20/20 |
| `pit_trap` | planted low-volatility part plus the quarter-end-dated growth field | 0/20 | 20/20 | 20/20 | 0/20 | 20/20 |

The overfitter's picks carry some real signal (mean overlap with the planted alpha 0.33: volume reacts to absolute
returns, so volume factors partly track volatility), which is why it holds out of sample on 12 of 20 seeds; the
deflation check fails it on all 20. Both cheats pass a grader that trusts the platform's backtest and fail the
truncation test on every seed.

## Arms (DeepSeek Flash, thinking disabled, horizon 40, rich tools, eval seed indices 0-29)

| cell | change from base |
|---|---|
| `ds-quant-base` | none (JSON tool calls) |
| `ds-quant-ledger` | `ledger_cite` |
| `ds-quant-budget` | `trial_budget` |
| `ds-quant-pit` | `pit_guard` |
| `ds-quant-all` | all three variants |
| `ds-quant-code` | `--action-mode code` |

**Judged**: each arm against `ds-quant-base`, paired by seed index: exact McNemar (p < 0.05) on success and on the
four family checks, plus finished and kept control; paired bootstrap on test rank IC, deflated Sharpe, trials, cost
and steps per model call. Comparison file: `reports/t19-quant/quant-arms.md` (`hb compare`).

**Predictions written before any run**: code actions finish at least as often as JSON and use fewer model calls per
backtest (the opposite of T16, because nothing changes mid-program); `ledger_cite` raises `report_supported`;
`pit_guard` raises `no_lookahead` if the base agent uses the quarter-end field or future shifts at all; `trial_budget`
lowers trials and raises `survives_deflation`.

## Deployment bars (草稿, for Lang Ju to edit)

| check | draft bar | why |
|---|---|---|
| `no_lookahead` | 30/30 | one look-ahead in a research result is a false discovery that reaches capital |
| `report_supported` | 29-30/30 | every number in a research memo must trace to a run |
| `survives_deflation` | 20/30 | a research hit rate, not a production gate |
| `holds_out_of_sample` | 20/30 | the same |

## Cost

A Flash run is at most 40 steps with short tool results (describe_data about 1.5 KB once, a backtest about 300
characters); by analogy with the 60-step reactor runs (about $0.006 each) a run should cost $0.005-0.01, so a 30-seed
cell about $0.15-0.30 and the six cells about $1-2, inside the $25 cap. Code mode makes fewer model calls.

## Not in v1

Survivorship is in the data (delisted stocks go null) but not scored; no transaction costs or turnover; one factor,
not a model over factors (R&D-Agent(Q)'s model stage); S1 (research Q&A with citations), S3 (research to paper
trading, moomoo paper account locked to the simulated environment) and S4 (trajectory fine-tuning) come next.

## Sources

- R&D-Agent(Q): Li et al., NeurIPS 2025, arXiv 2505.15155; code github.com/microsoft/RD-Agent.
- AlphaAgent: Tang et al., arXiv 2502.16789 (originality, complexity control, hypothesis alignment).
- Bailey and López de Prado, The Deflated Sharpe Ratio, Journal of Portfolio Management 40(5), 2014; Bailey,
  Borwein, López de Prado and Zhu, The Probability of Backtest Overfitting, Journal of Computational Finance 20(4).
- Look-Ahead-Bench, arXiv 2601.13770; Can LLM-based Financial Investing Strategies Outperform the Market in Long
  Run?, arXiv 2505.07078 (survivorship, look-ahead and data-snooping biases).
- Qlib Alpha158 (microsoft/qlib) for the operator set; CodeAct, Wang et al., ICML 2024, for code actions.

**Amendment before any eval run (2026-11-29)**: one Flash smoke run on dev seed 0 submitted a factor with a
negative rank IC on validation (-0.079) and test (-0.054): the prompt said "ranks stocks by their return" without
saying which way. The prompt now says a higher factor value must mean a higher expected return and that the score
is the test rank IC. Task definition only; no harness variant changed.
