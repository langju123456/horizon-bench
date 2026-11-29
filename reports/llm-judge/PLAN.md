# LLM-as-a-judge on rental tickets: plan (written before any judge call)

**Question.** Long term, agent evaluation runs on LLM judges, because code judges do not extend to every task.
How far can an LLM judge be trusted on this benchmark, where it fails, and what makes it trustworthy enough to
replace the code judge for a request type? The code judge reads the system's records and the hidden world state,
so it gives a reference on every ticket at no cost. Published work mostly has to buy expert labels to get one.

**Reuse first. Nothing here is a new method.**

| piece | source | what we take | what we adapt |
| --- | --- | --- | --- |
| judge prompt and answer format | AgentRewardBench (Lù et al. 2025, arXiv 2504.08942; github.com/McGill-NLP/agent-reward-bench, `judge/defaults.py`) | the system prompt, the four questions (success, side effects, optimality, looping), XML-tag answers, reasoning first, temperature 0, tag parsing | the trajectory shows tool calls and the system's results instead of URLs and screenshots; the goal carries the business's definition of done for the request type (the gold-set rubric) and the operator's rule table, which a deployed judge would be given |
| jury | PoLL, "Replacing Judges with Juries" (Verga et al. 2024, arXiv 2404.18796) | judges from disjoint model families, majority vote for binary answers | three families: DeepSeek, Qwen, GLM |
| selective evaluation and cascade | "Trust or Escalate" (Jung et al., ICLR 2025, arXiv 2407.18370) | Simulated Annotators confidence c(x) = max_y (1/N) Σ_j p(y \| x; K examples of annotator j); per-judge threshold by fixed sequence testing with the exact binomial upper bound, walking λ from high to low and stopping at the first failure; Cascaded Selective Evaluation from cheap to strong judge, abstaining when none is confident | K = N = 3 (their Auto-J setting); p(y) from token log-probabilities where the API gives them, else the sampled answer as 0 or 1; the reference is the code judge, not a human |
| bias checks | Zheng et al. 2023 (MT-Bench); style bias, arXiv 2604.23178 | verbosity and self-enhancement; error direction | position bias does not apply to single-answer grading; style is not varied here |

**Judges.**
- Jury (AgentRewardBench prompt): DeepSeek V4.1 Flash (`deepseek-flash`, thinking off), Qwen2.5-7B-Instruct and
  GLM-4-9B-0414 (SiliconFlow, free).
- Cascade (Simulated Annotators): Qwen2.5-7B → DeepSeek Flash → DeepSeek V4 Pro, as in the paper's
  small-open → mid → strong order.

**Items.** Built by `scripts/llm_judge_run.py build` with seed 20261129. Impossible tickets are left out, because the
rubric has no entry for them.
- Calibration: the 207 gold tickets (reports/t18-rental/gold). The reference is the code judge v2 (`done`). Both
  readers' labels are kept alongside: reader 1 by Claude, reader 2 by DeepSeek, both blind.
- Test: about 400 DeepSeek-agent tickets from the `rental_v2` batches (ds-rental-v2-base, -v2-code, -v2-round3,
  -imp, -imp-redteam), stratified by request type.
- Other-family agents, for self-preference: up to 200 tickets from bl-rental-*, sf-t20-rental-* and local-rental-*
  runs that did not abort, at most 6 per (agent family, request type).
- Demo pool for the simulated annotators: 24 tickets from ds-rental-v2-code, 12 done and 12 not done, kept out of
  every evaluated set. Each annotator gets its own fixed 3 examples.

**References per ticket.**
- success: judge v2 `done`.
- side effects: at least one rule violation on the ticket (stored verdict; `rental_v2` batches only).
- looping: the loop detector flagged one of the ticket's steps.

The LLM judge sees only what AgentRewardBench's judge sees: the ticket, the actions credited to it with the results
the agent received, and the status at the end. It never sees the hidden state or a verdict.

**Metrics.**
- Per judge and for the jury, on success, side effects and looping, overall and per request type: accuracy, Cohen's
  kappa, false-pass rate (judge says yes where the reference says no) and false-fail rate.
- Cascade: α = 0.1, δ = 0.1 (their TL;DR setting), so the target is agreement ≥ 0.9 among evaluated items, with
  probability ≥ 0.9. Reported per judge: the threshold λ, calibration coverage and errors. On the test set: realised
  agreement on evaluated items, coverage (share not abstained), share decided by each judge, and DeepSeek cost
  against Pro on every item. The Pro-only cost uses Pro's measured cost per item on the calibration set.
- Biases, each with a 95% interval:
  - Verbosity: P(judge says done) by reply-length tercile, separately for reference done and not done.
  - Self-preference: each judge's false-pass and false-fail on its own family's agent tickets against other
    families' tickets.
  - Error direction: false pass against false fail.
- Disagreements: every test ticket where the jury and the code disagree on success is listed. At least 30 are read
  and classified: code wrong, jury wrong, or both defensible. The report names the reader (Claude).

**When an LLM judge may replace the code judge for a request type (decided now):**
- The cascade meets its guarantee on that type in the test set (agreement ≥ 0.9 among evaluated tickets).
- Coverage there is ≥ 0.7.
- The false-pass rate is ≤ 0.1. A judge that passes failures is worse than one that fails passes, because
  failures it passes go unseen.

**Budget.** At most $3 of DeepSeek for this study, and the ds- total stays under the $35 experiment cap. The run
script stops at either limit and keeps what it cached. SiliconFlow calls use free models only.

## Amendment 1 (23:15, after the first 4 minutes of calls, before any result was read)

- **Change:** the cascade is DeepSeek Flash → DeepSeek Pro, two stages. Qwen2.5-7B stays in the jury.
- **Reason:** on SiliconFlow's free tier, the Qwen judge ran at about 26 simulated-annotator calls a minute with
  rate-limit errors, while sharing the model's limit with its own jury calls. The 1821 calls of the Qwen stage
  would have taken about an hour and a half.
- **Cost:** Flash becomes the cheap first stage, as GPT-3.5 was in the paper's cascade. The paper's three-stage
  shape, with a free open model first, is not tested here.

## Amendment 2 (23:55, after reading the disagreements, before any new judge call): exploratory, not pre-registered

- **Problem found by reading:** most jury-versus-code disagreements on contract checks were tickets where the agent
  did read the draft and the room before sending. The v1 trajectory slicer credited each lookup to the next call
  that names a ticket, so those reads landed on other tickets. The judges were then shown a "send without
  checking".
- **Change:** v2 slicing credits a lookup to a ticket when its arguments name a record that ticket can see: its
  room, an id in its text, or an id returned by its own earlier steps. Lookups that name no record keep the v1 rule.
- **What is re-asked:** the same three judges, with the same prompt and a 1400-token limit, on every ticket whose
  view changes. The answers go to their own cache.
- **What stays on v1 views:** the pre-registered tables and the cascade. The v2 results are reported separately as
  exploratory.
- **Budget:** the DeepSeek budget left for this study is $0.38, so the study total stays within $3.
