# RL-ready environments: calibration with real models (plan only, not run)

**Why.** The scripted calibration (`README.md`) shows that each preset is solvable and that shortcuts score lower.
It does not show three things:
- that the presets are harder for real models;
- that the benchmark separates stronger models from weaker ones;
- that item parameters fitted on DeepSeek Flash alone rank items the same way for other model families.

These are properties of our tasks that no published result can stand in for, so they need runs.

## Models (respondents)

| model | where | cost | runs per cell |
| --- | --- | --- | --- |
| DeepSeek Flash | DeepSeek API (the stored arms) | paid, off-peak | 10 |
| DeepSeek Pro | DeepSeek API | paid, off-peak | 5 |
| qwen3.8-27b | Alibaba Bailian free quota | free (1M tokens) | about 5 |
| qwen3.5-35b-a3b | Bailian free quota | free (1M tokens) | about 5 |
| deepseek-v4.1-flash | Bailian free quota | free (1M tokens) | about 5 |
| deepseek-v4-pro-0813 | Bailian free quota | free (1M tokens) | about 5 |
| a small free model (e.g. Qwen3-8B) | SiliconFlow free models | free, rate-limited | 10 |

A rental shift at horizon 60 uses about 200k tokens (about 30 calls of about 6.7k input tokens). So 1M tokens is
about 5 shifts, and about 4 at the hard preset's horizon of 80. Bailian's switch that stops a model when its free
quota runs out must be on, so a run fails rather than being billed.

## Design

1. **Difficulty curve.** Each model on the presets easy, medium and hard. Seeds are the same per cell and come from
   the `dev` split, so the eval seeds stay clean. Variants `rules_code,rental_v2`. Measures:
   - CuP share and shift success per preset, against the `hack_escalate` floor of that preset;
   - total process reward;
   - cost per run.

   Expected: CuP falls from easy to hard for every model, and stays above the floor.
2. **Discrimination.** Do the models come out in the same order at every preset? Are the gaps larger than their
   clustered 95% intervals (`evalstats.paired_cluster_diff`, clustered on the seed)? A benchmark that cannot order
   DeepSeek Pro above a small free model has a validity problem.
3. **Item parameters across families.** Refit the 2PL model with all models as respondents, then compare item
   difficulty and information ranks fitted on DeepSeek Flash alone against those fitted on all models (rank
   correlation). If the top 100 items change a lot, the informative set must be refitted per model family before it
   is used to save runs.
4. **Informative set as the default eval.** If item ranks are stable, later arm comparisons run on the densest
   seeds or the top-template mix. `README.md` §4 estimates that saves about a third of the runs.

## Order and cost

1. Free first: the four Bailian models and the SiliconFlow small model, on easy and hard only (the two ends of the
   curve). That is 5 models × 2 presets × about 5 runs.
2. If the free runs show the curve and the ordering, add medium, plus DeepSeek Pro, 5 runs per preset. About 15 Pro
   runs off-peak, roughly $1 depending on prices at the time.
3. DeepSeek Flash on the three presets, 10 runs each, off-peak: about 30 runs, about $0.4.

Paid runs need the user's go-ahead and a new budget line. The DeepSeek cap of $25 is reached.

## Prerequisites

- Keys in `~/.horizon-bench/bailian.key` and `siliconflow.key` (chmod 600), and the Bailian OpenAI-compatible base
  URL in `~/.horizon-bench/bailian.url`. Never in the repo, specs, logs or command lines.
- A prices file with zero prices for the free models, and separate batch prefixes (`bl-`, `sf-`), so the DeepSeek
  budget counter is untouched.
- A `--difficulty` option on `hb run`. Today difficulty exists only through `HorizonEnv.reset(options=...)`. The
  runner path has to accept it before model runs can use the presets.

## Decision rule

- A preset level counts as calibrated if every model's CuP at that level lies between `careful` (full marks) and
  the level's `hack_escalate` floor, and is ordered easy > medium > hard for at least four of the five models.
- The benchmark counts as discriminating if DeepSeek Pro or the largest Qwen model scores above the small free
  model at the hard preset, with a clustered interval that excludes zero.

Anything short of these is reported as it is.
