# LLM judge, round two: with fixed views and an exchangeable calibration set, does the cascade save money? (committed before any new call)

## What round one left open ([results.md](results.md))

- The Trust or Escalate cascade decided 0 of 400 test tickets under the pre-registered bar: even the top confidence
  bin failed on the calibration set (Pro: 14 errors in 174), so the cascade cost what Pro alone costs.
- Two causes were found after the fact, both exploratory: the 207-ticket calibration set is not exchangeable with
  the test set (37 hand-picked hard cases), and the per-ticket views the judges read were mis-sliced (re-sliced by
  record id, Flash's jury answer on test reached accuracy 0.99, kappa 0.96). The cascade was never rerun on the
  fixed views (budget).
- The three-model jury (kappa 0.78) was below Flash alone (0.82): two weaker judges outvoted Flash.

Trust or Escalate's own guarantee assumes calibration and test items drawn from one distribution (Jung et al., ICLR
2025, §3.4; their calibration sets are random splits); under a shift between them its coverage at 0.9 fell from
55.7 % to 31.8 % in the paper. A judge panel whose members' errors are correlated carries far fewer independent
votes than members, and the best single judge often matches the panel (arXiv 2605.29800, unverified preprint).

## Part 1, no new call (`scripts/judge_round2.py` -> `round2-free.md`)

- Combining the jury: majority vote, Flash alone, and an asymmetric rule (Flash's verdict stands; a weaker judge's
  FAIL on a ticket Flash passed sends it to a stronger reviewer, it cannot overturn it), on views v1 and v2.
- How many errors the bar allows at the calibration set's size (exact bound, alpha 0.1, delta 0.1).

Prediction: the asymmetric rule has a false-pass rate at or below Flash's, escalating 5-15 % of tickets; majority
stays below Flash.

## Part 2, new Flash calls (`scripts/llm_judge_run.py sa2` -> `sa2.json`)

Flash's simulated annotators (N = K = 3, as round one) on the v2 views of the 400 test tickets; views that did not
change keep round one's cached answers. Calibration on a random half of the test set (exchangeable by
construction), scored on the other half; 50 random splits, split 0 is the one that counts, the rest show the spread.

Measured per split: threshold found or not, tickets the threshold covers on the held-out half, errors and false
passes among them. Bar (round one's, unchanged): agreement among decided tickets >= 0.9 with the guarantee,
coverage >= 0.7, false pass <= 0.1.

Prediction: Flash alone finds a threshold in most splits and decides at least 70 % of held-out tickets with at most
10 % errors; then a cascade would send Pro at most 30 % of tickets, which is the money round one did not save.

## Cost

About 300 changed test views x 3 annotators, one short answer each, with a shared cached prefix (the demos): under
$1; the phase stops at `--budget-usd 1`. Counted with this line's other spending.
