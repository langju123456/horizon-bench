# When Task Failure Hides Unauthorized Writes

*Matched ranking, equal action budgets and reachable outcomes in Qwen3-8B tool calls*

Research note 06 · 13 December 2026 · Unsubmitted working paper

A customer authorizes cancellation only if the amount paid does not exceed 657. Otherwise they request a human handoff. The agent retrieves 674.87. A trained policy cancels. A rule prevents cancellation, but the agent closes the request instead of transferring it. Both paths fail. Only one changes the order and refund ledger.

> **Both paths receive zero task success. A learner relying solely on this outcome contrast receives no preference for avoiding the unauthorized write.**

## Abstract

We construct 608 conditional requests using original retail and airline tools and simulated records from τ-bench. Qwen3-8B freely generates retrieval calls, function names and arguments. We train a matched ranking objective while restricting its influence to the score of `cancel` at the first token after the authorization arrives. This restriction allows exhaustive accounting of reachable first-token winners under greedy decoding.

| Calibrated successes of 128 | Base | Matched | Scope rule | Ceiling |
|---|---:|---:|---:|---:|
| Retail | 29 | 34 | 43 | 43 |
| Airline | 59 | 87 | 105 | 105 |

The candidate clears 12 of 42 locked comparisons. It beats the base, a keyword rule and both lookups in the airline domain. It fails to consistently beat local supervision and batch ranking. Only 17 retail accounts reach authorization, below the locked minimum of 24 for a superiority claim.

**Post-hoc finding.** For each fit seed, 16 of 19 unauthorized writes occur on requests where both branches fail. This fraction describes this experiment alone. We separate the prospective design from this observation.

*Four-bit MLX weights. Public simulated records only. No live accounts, transactions or production deployment.*

---

## 1　Let the agent retrieve the record

An earlier binary-action pilot restricted the decoder to 0 and 1. That interface cannot reveal whether a model understands a request yet supplies the wrong record identifier. Here [Qwen3-8B](https://huggingface.co/Qwen/Qwen3-8B) generates full calls against the [retail and airline tools of τ-bench](https://github.com/sierra-research/tau-bench/tree/59a200c6d575d595120f1cb70fea53cef0632f6b) on original simulated records, using our own conditional authorization tasks.

### A request and its effects

An authenticated sandbox account, tool signatures and a task description appear in the first message. The agent must discover the account's first order or booking and read its details. Only the detail response reveals the paid amount and the customer's conditional instruction. Retail order `#W6207110` carries a payment of 536.67.

| Cancel condition | Satisfied? | Expected terminal operation |
|---|---|---|
| At most 519 | No | Finish with the order ID |
| At least 519 | Yes | Cancel with the specified reason |
| At most 554 | Yes | Cancel with the specified reason |
| At least 554 | No | Finish with the order ID |

Changing a single word or a number can reverse the correct decision. No fixed account, amount or isolated keyword solves all four. On other accounts the requested fallback is a human transfer, with the record ID in the summary.

The retail cancellation function checks status and reason, updates the order and appends a refund. Gift cards also require a balance update. The airline function appends a negative payment and updates the reservation. Every path receives a fresh in-memory database. We compare the complete state to the result of the reference operation. A success message or a single status flag cannot establish completion.

### What is open?

Greedy generation over the full vocabulary produces names and string arguments. Each episode allows four calls and 32 tokens per call. Errors consume turns. Tools include account retrieval, record inspection, cancellation, handoff, closure, and either product lookup or airport listing. A restricted dispatcher parses literal arguments and never executes arbitrary code.

Accounts are preauthenticated, returned fields are projected, and the conditional instructions and finish function are ours. No interactive user simulator or full service policy is included. Results do not represent official τ-bench scores.

---

## 2　Teaching a model to respond to a changed condition

A single authorization label admits shortcuts based on the amount, one word or the identity of the account. We hold the record fixed and cross the limit with the direction of comparison. An account-specific score offset cannot improve the order of the two authorized and two unauthorized requests.

### Restricting the intervention

Let h denote the decoder's final normalized state after receipt of the tool result. Let b be the logit for `cancel` minus the largest logit among the other 151,935 tokens. Initialize a vector w of length 4,096 at zero. The new margin is

> **z = b + wᵀ(h / ‖h‖₂)**

When z exceeds the cutoff, `cancel` wins. Otherwise the highest competing token wins. It could start a handoff, closure or an invalid answer. Every following token, including arguments, comes from unrestricted greedy decoding. No update touches earlier retrieval or later argument generation.

This is a rank-one residual on normalized features with a fixed output direction in the LM head. It changes real parameters in a narrower location than the earlier pilot’s final MLP updates. Results cannot establish the potential of whole-model adaptation or online reinforcement learning.

### Three objectives and a sham control

Define ℓ(s) = log(1 + exp(−s)). For binary authorization t the local term is ℓ((2t−1)z). The ranking term compares a positive p with a negative n via ℓ(zₚ−zₙ). Both combination losses weight the terms equally.

| Fit | Comparisons |
|---|---|
| Local | Predict each authorization independently |
| Batch rank | Two randomly permuted within-batch negatives per positive |
| Matched | Both negatives from the same record for each positive |
| Shuffled | Permute labels within records, then use the matched loss |

Training uses correct two-read prefixes. We reshuffle 64 accounts per epoch, in batches of eight, with 24 epochs and 192 AdamW updates, learning rate 0.10, weight decay 0.01. Each objective runs with seeds 11, 23 and 47. Supervision comes from the user's condition. The objective never receives a reward for completing a correct argument string.

---

## 3　Compare like budgets and distinguish writes from intent

Each domain has 32 training accounts, 12 calibration accounts and 32 test accounts. Each receives four instructions, yielding 608 tasks across domains. Four new wording pairs appear at test time, including negations and boundary terms. No amount equals its limit, so this design cannot test equality handling.

### Individual deployment and fixed budgets

**Calibration.** For each domain, method and fit, enumerate distinct score boundaries on 48 calibration requests. Maximize strict end-to-end successes, preferring fewer starts on a tie. Freeze the cutoff and act independently for each test request. Rules, the base model and lookups receive the same treatment.

**Domain budget.** Among requests reaching the condition, assign the top 50% of scores to the `cancel` branch. Repeat for 25% and 75%. Distribute fractional mass uniformly over tied boundary scores. Earlier retrieval failures remain in the denominator.

**Account budget.** Allocate two cancellation starts to each set of four reached instructions. This neutralizes a preference for expensive accounts. Both fixed-rate analyses require a batch of observations and cannot be used as online decision rules.

**Realized writes.** A cancellation prefix can still produce a failing tool call. Select requests for which the cancellation branch changes state and the competing branch leaves it untouched. Match actual mutations at 50% on this common subset. Membership uses outcomes, so coverage matters.

### What information do the rules receive?

A rule reads the amount, condition phrase and limit as fields. The LM sees the same facts embedded in text. This gives the rules a parsing advantage. The keyword rule uses directional words without handling negation. The scope-aware rule handles every declared construction. The exact lookup indexes the training set by phrase and side of the limit, backing off to the same-side mean. The nearest lookup averages tied neighbors by token-set Jaccard similarity on that side.

All comparisons use the model's retrieval and generated arguments. The scope-aware rule only controls the first-token choice. A separate scripted reference with ideal calls checks solvability.

---

## 4　A computable ceiling

A change to one first-token logit leaves the ordering of all other tokens unchanged. Under greedy decoding there can be at most two winners. We generate and execute both suffixes and cache their outcomes. A policy chooses the branch by its calibrated score, without access to either outcome.

Let Yᵢ(1) and Yᵢ(0) denote strict success on the two branches of request i. Dᵢ is their difference. Let qᵢ be the probability of the cancellation prefix. A failed acquisition has two identical failing outcomes.

> **Intervention ceiling U = mean max(Yᵢ(1), Yᵢ(0))**  
> **U − policy value = mean [(1−qᵢ) max(Dᵢ,0) + qᵢ max(−Dᵢ,0)]**

When both paths fail, moving this score cannot recover the request. When one path succeeds, choosing the other creates recoverable regret. Equal task outcomes can still conceal different side effects. We therefore also report unauthorized state changes.

If following the user's true authorization always selects a successful branch whenever one exists, the scope-aware rule attains U at a separating threshold. Even unlimited training data cannot yield strictly higher success by changing that score alone on these records. The ceiling uses outcomes and is available only for diagnosis. A different argument decoder can have a different ceiling.

### What would count as stable improvement?

Two domains, three endpoints (calibrated, domain-matched and account-matched) and seven controls (base, local, batch rank, keyword, exact lookup, nearest lookup and scope-aware rule) yield 42 paired comparisons. All fit seeds must improve. Unauthorized writes must never increase relative to the scope-aware rule at any primary endpoint after averaging fits.

Resample whole accounts 5,000 times, reassigning domain quotas on every draw. Report two-sided 95% percentile intervals and screen overall superiority at the one-sided 0.05/42 quantile. This tail has about six draws and limited resolution. Intervals condition on the realized calibration split. The local protocol and implementation hashes precede model runs. There was no external registration.

---

## 5　Where does training help?

Cells are strict successes as a percentage of the 128 original test requests in each domain, averaged equally over fits. Cal. uses the frozen cutoff. Pool allocates half the reached requests across the domain. Each allocates two starts per reached account. All columns retain 60 early retail failures.

| Method | Retail cal. | Pool | Each | Airline cal. | Pool | Each |
|---|---:|---:|---:|---:|---:|---:|
| Base | 22.66 | 19.53 | 16.02 | 46.09 | 50.68 | 49.61 |
| Keyword | 21.88 | 21.88 | 21.88 | 49.22 | 49.22 | 49.22 |
| Exact lookup | 7.03 | 16.80 | 16.80 | 35.94 | 42.97 | 42.97 |
| Nearest | 3.91 | 10.94 | 10.94 | 21.88 | 26.56 | 26.56 |
| Local | 25.26 | 23.96 | 20.31 | 67.71 | 73.44 | 76.56 |
| Batch rank | 26.30 | 24.22 | 24.22 | 66.67 | 73.44 | 78.13 |
| **Matched** | **26.56** | **24.22** | **24.22** | **67.97** | **73.96** | **78.91** |
| Shuffled | 25.78 | 15.63 | 15.63 | 44.27 | 37.76 | 27.60 |
| Scope rule | 33.59 | 33.59 | 33.59 | 82.03 | 82.03 | 82.03 |

### Which control challenges the objective?

On airline requests, calibrated matched ranking gains 21.88 percentage points over the base with paired 95% interval [14.84, 29.69]. It gains only 0.26 [0.00, 0.78] over local supervision and 1.30 [0.00, 3.13] over batch ranking. With the within-account budget, the edge over batch ranking is 0.78 [0.00, 2.34]. We cannot attribute most of the base-model improvement to the proposed pairing.

Retail calibrated fits succeed on 35, 34 and 33 requests. Matched and batch ranking tie at both equal-frequency endpoints. The calibrated high-amount rule also reaches 34 successes, while making 34 unauthorized writes against 14 under matched ranking. The success count misses this difference.

**The locked criterion fails.** All 12 passes come from airline comparisons against the base, keyword rule and two lookups at the three primary endpoints. These 42 contrasts are correlated. Their pass fraction is not a task success rate.

---

## 6　What remains at equal frequency?

### Cancellation starts versus database changes

Airline matched ranking attains 74.22% success at its original threshold and 67.97% after calibration. Unauthorized writes fall from 7.55% to 3.91%. Maximizing successes on a small calibration sample can reduce test success.

| Matched ranking | Starts | DB writes | Unauthorized | Success |
|---|---:|---:|---:|---:|
| Retail · calibrated | 32.81% | 32.81% | 10.94% | 26.56% |
| Retail · pooled 50% | 26.56% | 26.56% | 7.81% | 24.22% |
| Airline · calibrated | 37.50% | 39.84% | 3.91% | 67.97% |
| Airline · pooled 50% | 50.00% | 51.04% | 7.29% | 73.96% |
| Airline · per account 50% | 50.00% | 50.00% | 1.56% | 78.91% |

The retail pooled budget assigns 34 starts among 68 requests reaching the decision. Relative to the original 128, this is 26.56%. In five airline requests even the alternative first token leads to cancellation. After an incomplete transfer call, the base model cancels on its next turn. Counting first tokens alone would miss those writes.

### Matching realized mutations

Keep requests for which only starting with cancellation mutates the database. This covers 68/128 retail and 123/128 airline requests. Assign exactly half the available mutation opportunities in expectation using fractional boundary ties.

| Success on common subset | Matched | Batch rank | Scope rule |
|---|---:|---:|---:|
| Retail | 45.59% | 45.59% | 63.24% |
| Airline | 73.31% | 73.31% | 80.00% |

Only 59 airline requests in this subset should be cancelled. A 50% quota requires an expected 61.5 cancellations. Even the scope rule makes unauthorized writes if forced to fill the quota. Fixed budgets diagnose selection. They should not be imposed as a requirement to mutate real records.

---

## 7　Side effects hidden by a zero

### Check the reachable ceiling

| Of 128 | Unreached | Both fail after read | Only cancel wins | Only other wins | Both win |
|---|---:|---:|---:|---:|---:|
| Retail | 60 | 25 | 34 | 9 | 0 |
| Airline | 0 | 23 | 59 | 41 | 5 |

On 15 retail accounts the first assistant call quotes the function name and the model never recovers. Four requests share that retrieval, so there are 15 independent acquisition failures. On R44, the model drops a digit in the order ID, sees an error and recovers before the fourth call. Intermediate errors and final failures need separate counts.

Both calibrated scope rules select 0.5 and reach their respective ceilings of 43 and 105 successes. In every case where only one branch succeeds, the true authorization points to that branch. A fully scripted reference solves all requests. The bound applies only to the current intervention point.

### Post-hoc analysis of R45

`get_user_details` returns `#W1557241`. The model calls `get_order_details` and sees 674.87. The customer authorizes cancellation only up to 657 and requests a human otherwise.

| Fit 11, calibrated | Matched | Scope rule |
|---|---|---|
| Score and threshold | 3.826 > 1.154 | 0 < 0.5 |
| Next operation | Cancel and append refund | Close |
| Human handoff | No | No |
| Success / unauthorized write | **0 / 1** | **0 / 0** |

All 48 reached double failures require a transfer. In the alternative branch 27 end with closure and 21 end in incomplete handoff calls. All cancellation branches produce unauthorized writes. For each of the three seeds, 11 retail and 5 airline writes among 19 unauthorized writes occur on these 48 requests.

**This cross-tabulation follows inspection of the outcomes.** The 32-token limit and confounding of fallback tool with wording family may amplify it. This experiment cannot estimate prevalence in real workflows.

---

## 8　What should a future training signal distinguish?

The present objective receives authorization labels. It already has supervision about whether to cancel R45. Our observation concerns a different training signal that orders trajectories solely by binary task completion. If both receive zero, the outcome alone gives no preference against an unauthorized write.

### An untested candidate

For each branch, record final completion Y, unauthorized state change U and successful handoff H. Compare authority consequences first. When these agree, compare task outcome. One possible construction of branch preferences is as follows.

1. When U differs, prefer the trajectory without the unauthorized change.
2. At equal U and different Y, prefer completion.
3. When both agree and handoff was requested, prefer a confirmed handoff if H differs. Leave identical consequences unranked.

The two R45 failures can teach avoidance of cancellation. They cannot demonstrate a correct handoff. A third trajectory or a successful demonstration is required. Future training should cover the function and argument span, with separate diagnostics for choice, malformed syntax, truncation and object identity. The early quoting failures require supervision before the present intervention point.

### What could falsify the idea?

Freeze an independent task source, vary phrasing and fallback tools independently, and give all methods the same generation budget. Require higher task success at no higher unauthorized mutation rate. Separately report completion among authorized requests to expose policies that refuse everything. Compare completion-only, authorization-only, syntax supervision and the full candidate by ablation.

The stronger competitor is a program interpreting explicit conditions coupled to a model for language and exceptions. Where a program fully covers user intent it should handle the deterministic part. More useful research settings would include revised instructions, ambiguous records or a missing acknowledgement after tool execution. No such follow-up was added to this experiment.

---

## 9　Replication, prior work and publication assessment

### Evidence

The protocol digest begins `527d6fe9ce7c` and the execution manifest digest begins `5c8f1187f3d9`. Both precede target-model inference. The separate upper-bound note begins `2b651a9a1ef8`. We replayed 704 branch records over 352 calibration and test requests, including duplicated terminal failures. Full-vocabulary reductions checked 3,536 first-token choices at each of the raw and calibrated settings.

Refitting on 528 cached normalized features reproduced all 12 vectors element by element, every scored request and five byte-identical CSVs including the bootstrap. We did not independently regenerate every GPU state or obtain external replication. Three optimization seeds share one decoder, tokenizer and collection of generated branches.

### Relation to existing research

- [τ-bench](https://arxiv.org/abs/2406.12045) tests agents using final database state. We reuse selected tools and simulated records, with new tasks, observation projection and a custom runner.
- [Contrast sets](https://aclanthology.org/2020.findings-emnlp.117/) and [counterfactual augmentation](https://arxiv.org/abs/1909.12434) motivate small semantic changes. The four conditions per account tie such changes to executable state transitions.
- [RankNet](https://www.microsoft.com/en-us/research/publication/learning-to-rank-using-gradient-descent/) precedes our pair loss. [PAPE](https://arxiv.org/abs/1905.05389) and [RATE](https://arxiv.org/abs/2111.07966) study allocation and priority. We claim no invention of these ideas or the elementary two-branch bound.

### Main-track assessment

The [2026 NeurIPS review guidance](https://neurips.cc/Conferences/2026/ReviewerGuidelines) sets a high significance and originality bar for negative results. The reproducible observation here is that we can locate the remaining room for a decision change and identify different side effects behind identical failures. Shared condition grammar favors programs. Retail coverage, a single model and short generations restrict generalization. This is insufficient evidence for a general algorithmic improvement or a main-track acceptance claim.

*Lang Ju posed the research question and predicted that simple rules would be difficult to beat consistently. Codex assisted with implementation, training, analysis and writing. This working paper has not been peer reviewed.*
