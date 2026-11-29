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

29 tickets: jury says done where the code says not done on 6, the reverse on 23. Read and classified: 0 (reader: Claude, reading the full ticket view and the system's records). Verdicts: {}. Every one is listed in [disagreements.md](disagreements.md), with the 19 disagreements on other-family agents after them.

DeepSeek spend: jury $0.595, simulated annotators $2.003.

