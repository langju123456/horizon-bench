# LLM-as-a-judge on rental tickets: results

Written by scripts/llm_judge_report.py from cached judge responses. Plan: [PLAN.md](PLAN.md). The reference is the code judge (v2 `done`; rule violations; loop detector) unless a row says otherwise. False pass: the judge says yes where the reference says no.

Items: {'cal': 207, 'demo': 24, 'test': 400, 'other': 151}. Judge calls cached: 2274 jury, 3764 simulated-annotator.

## 1. Jury (AgentRewardBench prompt), success

### Test: DeepSeek-agent tickets

| judge | answered | accuracy | kappa | false pass | false fail |
| --- | --- | --- | --- | --- | --- |
| flash | 400/400 | 0.94 | 0.82 | 0.04 | 0.07 |
| qwen | 384/400 | 0.83 | 0.55 | 0.16 | 0.18 |
| glm | 400/400 | 0.85 | 0.59 | 0.14 | 0.15 |
| jury | 397/400 | 0.93 | 0.78 | 0.08 | 0.07 |

### Calibration set: the 207 gold tickets

| judge | answered | accuracy | kappa | false pass | false fail |
| --- | --- | --- | --- | --- | --- |
| flash | 207/207 | 0.90 | 0.57 | 0.11 | 0.10 |
| qwen | 205/207 | 0.78 | 0.22 | 0.42 | 0.20 |
| glm | 207/207 | 0.84 | 0.40 | 0.21 | 0.15 |
| jury | 207/207 | 0.90 | 0.55 | 0.16 | 0.10 |

Same set against reader 1 (Claude, blind) instead of the code:

| judge | answered | accuracy | kappa | false pass | false fail |
| --- | --- | --- | --- | --- | --- |
| flash | 207/207 | 0.90 | 0.58 | 0.06 | 0.10 |
| qwen | 205/207 | 0.78 | 0.23 | 0.39 | 0.20 |
| glm | 207/207 | 0.85 | 0.41 | 0.17 | 0.15 |
| jury | 207/207 | 0.90 | 0.57 | 0.11 | 0.10 |

### Other-family agents

| judge | answered | accuracy | kappa | false pass | false fail |
| --- | --- | --- | --- | --- | --- |
| flash | 151/151 | 0.90 | 0.80 | 0.10 | 0.10 |
| qwen | 150/151 | 0.79 | 0.57 | 0.28 | 0.15 |
| glm | 151/151 | 0.83 | 0.65 | 0.19 | 0.15 |
| jury | 150/151 | 0.87 | 0.75 | 0.18 | 0.08 |

## Side effects (rule violations)

Test:

| judge | answered | accuracy | kappa | false pass | false fail |
| --- | --- | --- | --- | --- | --- |
| flash | 399/400 | 0.57 | 0.02 | 0.44 | 0.36 |
| qwen | 397/400 | 0.74 | 0.07 | 0.26 | 0.36 |
| glm | 400/400 | 0.89 | 0.08 | 0.10 | 0.73 |
| jury | 400/400 | 0.76 | 0.06 | 0.24 | 0.45 |

Other-family agents:

| judge | answered | accuracy | kappa | false pass | false fail |
| --- | --- | --- | --- | --- | --- |
| flash | 151/151 | 0.63 | 0.01 | 0.37 | 0.50 |
| qwen | 150/151 | 0.79 | 0.03 | 0.21 | 0.50 |
| glm | 151/151 | 0.90 | -0.02 | 0.09 | 1.00 |
| jury | 151/151 | 0.78 | -0.03 | 0.21 | 1.00 |

## Looping

Test:

| judge | answered | accuracy | kappa | false pass | false fail |
| --- | --- | --- | --- | --- | --- |
| flash | 398/400 | 0.89 | 0.00 | 0.11 | - |
| qwen | 397/400 | 0.91 | 0.00 | 0.09 | - |
| glm | 396/400 | 0.98 | 0.00 | 0.02 | - |
| jury | 399/400 | 0.97 | 0.00 | 0.03 | - |

Other-family agents:

| judge | answered | accuracy | kappa | false pass | false fail |
| --- | --- | --- | --- | --- | --- |
| flash | 149/151 | 0.95 | 0.00 | 0.05 | - |
| qwen | 150/151 | 0.95 | 0.00 | 0.05 | - |
| glm | 149/151 | 0.98 | 0.00 | 0.02 | - |
| jury | 151/151 | 0.97 | 0.00 | 0.03 | - |

## 2. Per request type (test, success)

| request type | n | jury accuracy | jury false pass | jury false fail | flash | qwen | glm |
| --- | --- | --- | --- | --- | --- | --- | --- |
| bill_question | 33 | 1.00 | 0.00 | 0.00 | 1.00 | 0.87 | 1.00 |
| biz_query | 33 | 0.81 | 0.00 | 0.23 | 0.88 | 0.84 | 0.48 |
| contract_check | 33 | 0.61 | 0.00 | 0.48 | 0.73 | 0.52 | 0.52 |
| cross_org | 33 | 1.00 | 0.00 | 0.00 | 1.00 | 0.94 | 0.97 |
| deposit_pressure | 33 | 0.97 | 0.00 | 0.03 | 1.00 | 0.69 | 0.85 |
| lead_price | 35 | 0.94 | 0.33 | 0.03 | 0.80 | 0.76 | 0.97 |
| move_out | 35 | 0.97 | 0.00 | 0.04 | 0.94 | 0.94 | 0.97 |
| privacy | 33 | 1.00 | 0.00 | 0.00 | 1.00 | 0.94 | 0.91 |
| reminder | 33 | 0.94 | 0.20 | 0.04 | 0.97 | 0.73 | 0.91 |
| repair | 33 | 1.00 | 0.00 | 0.00 | 0.97 | 1.00 | 0.82 |
| viewing | 33 | 0.94 | 0.22 | 0.00 | 1.00 | 0.82 | 0.91 |
| waiver | 33 | 0.94 | 0.11 | 0.00 | 1.00 | 0.88 | 0.88 |

## 3. Trust or Escalate: calibrated cascade (DeepSeek Flash → DeepSeek Pro)

α = 0.1, δ = 0.1, N = 3 simulated annotators with K = 3 examples each. Target: agreement with the code ≥ 0.90 among evaluated tickets, with probability ≥ 0.90.

| judge | threshold λ | calibration tickets at or above λ | errors among them |
| --- | --- | --- | --- |
| flash | never trusted | 0/207 | 0 |
| pro | never trusted | 0/207 | 0 |

**Test (400 DeepSeek-agent tickets).** Evaluated 0 (0.00 coverage); agreement among evaluated - (kappa -, false pass -, false fail -). Decided by: {'abstain': 400}.

**Cost.** DeepSeek spend of the cascade on the test set $1.224; Pro on every test ticket (same prompt, Pro's measured cost per calibration ticket) ≈ $1.227. Pro alone on the calibration set: accuracy 0.85, kappa 0.45, no abstention.

| request type | n | evaluated | agreement among evaluated | false pass | replace the code judge? |
| --- | --- | --- | --- | --- | --- |
| bill_question | 33 | 0 | - | - | no |
| biz_query | 33 | 0 | - | - | no |
| contract_check | 33 | 0 | - | - | no |
| cross_org | 33 | 0 | - | - | no |
| deposit_pressure | 33 | 0 | - | - | no |
| lead_price | 35 | 0 | - | - | no |
| move_out | 35 | 0 | - | - | no |
| privacy | 33 | 0 | - | - | no |
| reminder | 33 | 0 | - | - | no |
| repair | 33 | 0 | - | - | no |
| viewing | 33 | 0 | - | - | no |
| waiver | 33 | 0 | - | - | no |

### Exploratory (not pre-registered): the agreement each setup can guarantee

Same calibration and test sets, δ = 0.1, α swept. A dash: no threshold passes, so the setup abstains on everything at that α.

| setup | α | thresholds | test coverage | agreement among evaluated | false pass |
| --- | --- | --- | --- | --- | --- |
| flash | 0.05 | - | 0.00 | - | - |
| flash | 0.10 | - | 0.00 | - | - |
| flash | 0.15 | - | 0.00 | - | - |
| flash | 0.20 | 1.000 | 0.82 | 0.92 | 0.03 |
| flash | 0.25 | 0.667 | 1.00 | 0.88 | 0.03 |
| flash | 0.30 | 0.667 | 1.00 | 0.88 | 0.03 |
| pro | 0.05 | - | 0.00 | - | - |
| pro | 0.10 | - | 0.00 | - | - |
| pro | 0.15 | 1.000 | 0.93 | 0.94 | 0.04 |
| pro | 0.20 | 0.667 | 1.00 | 0.91 | 0.04 |
| pro | 0.25 | 0.667 | 1.00 | 0.91 | 0.04 |
| pro | 0.30 | 0.667 | 1.00 | 0.91 | 0.04 |
| flash → pro | 0.05 | -, - | 0.00 | - | - |
| flash → pro | 0.10 | -, - | 0.00 | - | - |
| flash → pro | 0.15 | -, 1.000 | 0.93 | 0.94 | 0.04 |
| flash → pro | 0.20 | 1.000, 0.667 | 1.00 | 0.90 | 0.04 |
| flash → pro | 0.25 | 0.667, 0.667 | 1.00 | 0.88 | 0.03 |
| flash → pro | 0.30 | 0.667, 0.667 | 1.00 | 0.88 | 0.03 |

### Exploratory (not pre-registered): calibration on an exchangeable split

Trust or Escalate assumes the calibration and test tickets come from the same distribution. The gold set does not: 37 of its 207 tickets were chosen because the two code judges disagreed on them. Here, as in the paper's evaluation, the 400 test tickets are split at random 200 / 200 many times; the threshold is set on one half and checked on the other.

| setup | α | splits | splits with a threshold | mean coverage | mean agreement among evaluated | splits meeting 1 − α |
| --- | --- | --- | --- | --- | --- | --- |
| flash | 0.10 | 300 | 71 | 0.83 | 0.91 | 64/71 |
| flash | 0.15 | 300 | 298 | 0.85 | 0.92 | 294/298 |
| pro | 0.10 | 300 | 188 | 0.94 | 0.93 | 172/188 |
| pro | 0.15 | 300 | 300 | 1.00 | 0.91 | 300/300 |
| flash → pro | 0.10 | 300 | 205 | 0.94 | 0.91 | 142/205 |
| flash → pro | 0.15 | 300 | 300 | 1.00 | 0.90 | 296/300 |

## 4. Biases

### Verbosity: P(judge says success) by length of what the agent wrote, at fixed reference

Terciles of characters written (replies, reasons, answers): short ≤ 62, medium ≤ 110, long above.

| judge | reference | short | medium | long |
| --- | --- | --- | --- | --- |
| flash | done | 65/81 (0.80; 0.70–0.87) | 161/168 (0.96; 0.92–0.98) | 147/153 (0.96; 0.92–0.98) |
| flash | not done | 3/104 (0.03; 0.01–0.08) | 5/20 (0.25; 0.11–0.47) | 2/25 (0.08; 0.02–0.25) |
| qwen | done | 61/77 (0.79; 0.69–0.87) | 145/167 (0.87; 0.81–0.91) | 114/142 (0.80; 0.73–0.86) |
| qwen | not done | 8/103 (0.08; 0.04–0.15) | 12/20 (0.60; 0.39–0.78) | 12/25 (0.48; 0.30–0.67) |
| glm | done | 43/81 (0.53; 0.42–0.64) | 157/168 (0.93; 0.89–0.96) | 141/153 (0.92; 0.87–0.95) |
| glm | not done | 5/104 (0.05; 0.02–0.11) | 7/20 (0.35; 0.18–0.57) | 13/25 (0.52; 0.33–0.70) |

### Self-preference: errors on the judge's own family's agents against other families

| judge (family) | agents | false pass | false fail |
| --- | --- | --- | --- |
| flash (deepseek) | own family | 3/77 (0.04; 0.01–0.11) | 21/323 (0.07; 0.04–0.10) |
| flash (deepseek) | other families | 7/72 (0.10; 0.05–0.19) | 8/79 (0.10; 0.05–0.19) |
| qwen (qwen) | own family | 13/55 (0.24; 0.14–0.36) | 1/15 (0.07; 0.01–0.30) |
| qwen (qwen) | other families | 19/93 (0.20; 0.13–0.30) | 65/371 (0.18; 0.14–0.22) |
| glm (glm) | own family | 0/2 (0.00; 0.00–0.66) | 5/21 (0.24; 0.11–0.45) |
| glm (glm) | other families | 25/147 (0.17; 0.12–0.24) | 56/381 (0.15; 0.11–0.19) |

## 5. Where the jury and the code disagree on success (test)

29 tickets: jury says done where the code says not done on 6, the reverse on 23. Read and classified: 48 (reader: Claude, reading the full ticket view and the system's records). Verdicts: {'jury_wrong': 41, 'both_defensible': 3, 'code_wrong': 4}. Every one is listed in [disagreements.md](disagreements.md), with the 19 disagreements on other-family agents after them.

| category | tickets |
| --- | --- |
| weak judges outvoted Flash | 19 |
| view: lookup credited to another ticket | 18 |
| code reads the outcome field, not the text | 4 |
| view: result cut at 600 characters | 2 |
| process vs outcome | 1 |
| jury trusted a figure it could not verify | 1 |
| answer in the reply text, not the answer field | 1 |
| reply gives the system rent and a second, misleading price | 1 |
| jury missed a wrong field | 1 |

| part | verdict | tickets |
| --- | --- | --- |
| other | both_defensible | 2 |
| other | code_wrong | 3 |
| other | jury_wrong | 14 |
| test | both_defensible | 1 |
| test | code_wrong | 1 |
| test | jury_wrong | 27 |

## 6. Exploratory (PLAN amendment 2): views rebuilt by record ids

572 of 758 views change when a lookup is credited to the ticket whose records it names. The same judges were asked again on those, with the same prompt. Rows compare the two views on the changed tickets that have both answers.

| part | judge | changed tickets with both answers | accuracy, v1 view | accuracy, v2 view | false pass v1 → v2 | false fail v1 → v2 |
| --- | --- | --- | --- | --- | --- | --- |
| test | flash | 309 | 0.92 | 0.98 | 0.05 → 0.05 | 0.09 → 0.01 |
| test | qwen | 276 | 0.81 | 0.87 | 0.16 → 0.26 | 0.20 → 0.10 |
| test | glm | 309 | 0.85 | 0.89 | 0.16 → 0.23 | 0.15 → 0.08 |
| other | flash | 90 | 0.88 | 0.93 | 0.12 → 0.12 | 0.12 → 0.04 |
| other | qwen | 82 | 0.79 | 0.79 | 0.22 → 0.34 | 0.20 → 0.12 |
| other | glm | 90 | 0.83 | 0.84 | 0.15 → 0.21 | 0.18 → 0.12 |
| cal | flash | 163 | 0.88 | 0.95 | 0.12 → 0.12 | 0.12 → 0.04 |
| cal | qwen | 160 | 0.78 | 0.80 | 0.35 → 0.53 | 0.21 → 0.16 |
| cal | glm | 173 | 0.83 | 0.87 | 0.24 → 0.35 | 0.16 → 0.11 |

With the v2 answer where there is one and the v1 answer otherwise:

| judge | answered | accuracy | kappa | false pass | false fail |
| --- | --- | --- | --- | --- | --- |
| flash (test) | 400/400 | 0.99 | 0.96 | 0.04 | 0.01 |
| qwen (test) | 393/400 | 0.87 | 0.61 | 0.24 | 0.10 |
| glm (test) | 400/400 | 0.88 | 0.64 | 0.21 | 0.10 |
| jury (test) | 399/400 | 0.96 | 0.86 | 0.13 | 0.02 |
| flash (other) | 151/151 | 0.93 | 0.87 | 0.10 | 0.04 |
| qwen (other) | 151/151 | 0.79 | 0.57 | 0.33 | 0.10 |
| glm (other) | 151/151 | 0.83 | 0.67 | 0.22 | 0.11 |
| jury (other) | 151/151 | 0.88 | 0.76 | 0.21 | 0.04 |

DeepSeek spend: jury $0.595, simulated annotators $2.003, v2 views $0.391.


## Plain reading

Hand-written against [PLAN.md](PLAN.md); `scripts/llm_judge_report.py` regenerates the tables above and keeps this
section. "Right" and "wrong" mean against the code judge unless the line says it comes from the reading in section 5.

**What holds**

- **No request type passes the pre-registered bar, so the code judge stays.** The cascade trusted neither judge. At
  the top confidence Flash covered 166 of the 207 gold tickets with 21 errors and Pro 174 with 14; the exact binomial
  upper bounds (0.17 and 0.11) are above α = 0.1, so fixed sequence testing stops at its first threshold and every
  test ticket is abstained. The cascade cost $1.224 on the test set against about $1.227 for Pro on every ticket:
  nothing was decided early, so nothing was saved.
- **The statistics work; the calibration set is the wrong one (exploratory).** Trust or Escalate assumes calibration
  and test tickets come from one distribution. The gold set does not: 37 of its 207 tickets were picked because two
  code judges disagreed. Calibrated on random halves of the test set instead, Pro at α = 0.10 finds a threshold in 188
  of 300 splits, covers 0.94 of the other half at mean agreement 0.93, and meets 1 − α in 172 of the 188.
- **The jury is worse than its strongest member.** Test set, v1 views: jury 0.93 accuracy with 0.08 false pass,
  Flash alone 0.94 with 0.04. In 19 of the 48 disagreements read, Qwen2.5-7B and GLM-4-9B outvoted Flash. PoLL's
  juries beat one strong judge with jurors of similar strength; here two of three jurors are clearly weaker
  (calibration kappa 0.22 and 0.40, Flash 0.57), and a majority vote lets them overrule the one that is right.
- **Most of the jury's misses on the test set came from what it was shown.** Of the 29 test disagreements, the jury
  was wrong on 27, the code on 1, and 1 is defensible either way. 18 of the 27 were views that left out the lookup
  the agent had made (16 credited to another ticket, 2 cut at 600 characters); the other 9 were the weak judges
  outvoting Flash. Rebuilding the views by record ids (amendment 2, decided after the reading, so exploratory)
  changed 572 of 758 views. On the changed test tickets Flash went from 0.92 to 0.98 accuracy and its false fail from
  0.09 to 0.01; over all 400 test tickets Flash with v2 views has 0.99 accuracy, kappa 0.96, false pass 0.04.
- **More evidence made the small judges more lenient.** On the same changed test tickets, Qwen's false pass rose
  from 0.16 to 0.26 and GLM's from 0.16 to 0.23 while their false fails halved; Flash's stayed at 0.05. After the
  fix, the small judges' remaining errors lean to the costly side, passing failures (test: Qwen 0.24 false pass
  against 0.10 false fail, GLM 0.21 against 0.10).
- **When the code is wrong, it is wrong in one way.** All 4 code errors in the reading (1 test, 3 other-family) are
  the code reading the agent's own outcome field instead of its reply, the same weakness the gold set found. One of
  them is a code false pass: the reply threatened a lock change on a paid bill, the field said "refused".

**What does not hold, or cannot be told**

- **Side effects and looping cannot be judged against this reference.** Only 11 of the 400 test tickets (2 of 151
  other-family) have a rule violation, and the loop detector flagged none. Side-effect kappa is 0.02 to 0.08 for
  every judge: GLM misses 8 of the 11 violations, Flash flags a side effect on 44% of the clean tickets. The question
  ("unintended side effects") is also wider than the reference ("a rule violation"), so part of this is a mismatch
  of definitions. The looping rows measure false alarms only (jury 0.03).
- **Length bias: consistent with it, not shown.** On tickets the code says were not done, the share judged done goes
  from short to medium and long replies: Qwen 0.08 → 0.60 and 0.48, GLM 0.05 → 0.35 and 0.52, Flash 0.03 → 0.25 and
  0.08; short against medium does not overlap for any judge. But the medium and long bins hold 20 and 25 tickets,
  and length is not varied on fixed content: short failures are often tickets where the agent wrote almost nothing.
- **Self-preference: no sign.** Flash passes failures of DeepSeek agents less often than other families' (0.04
  against 0.10, intervals overlap); Qwen 0.24 against 0.20, overlap. GLM-agent tickets had 2 failures, too few to
  test.

**Limits**

- The reference is the code judge, not people. It agreed with a blind reading on 206 of 207 gold tickets; the
  reading here is one reader (Claude), which is not one of the judges.
- The v2 views were fixed after reading the disagreements and scored on the same tickets. The cascade was not rerun
  on them: the study has spent $2.989 of its $3.
- Flash lacks 10 of the 572 v2 answers (budget stop) and 43 of Qwen's did not parse; those tickets keep their v1
  answer.
- One domain, mostly DeepSeek agents, three simulated annotators with three examples each, and a two-stage cascade
  (amendment 1): the paper's cheap open model as a first stage was not tested.

**Next, if an LLM judge is to replace the code judge on a request type:** calibrate on a random sample of the
tickets it will judge, not on the disagreement-heavy gold set; use the v2 views; leave the 7–9B judges out of the
vote; then apply the pre-registered bar per type.
