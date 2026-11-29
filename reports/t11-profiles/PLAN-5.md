# T11 round 5: `hb tune` again, with the acceptance rule that round 4 showed was needed (committed before the run)

**Why** (`tune/ds-tune-flash/tune-log.jsonl`): in round 4 the loop's rule `targets` required the targeted check
to pass in all three runs on at least one targeted seed. In iteration 2 the proposer offered `step_budget_notice`;
on the 20 dev seeds it fixed called finish on 12 seeds and broke none (exact McNemar p < 0.001) and fixed correct
reports on 7 against 1, but no targeted seed had a correct report in all three runs, so the change was rolled back.
Flash's outcome on one seed varies from run to run even at temperature 0 (T6: 11 trajectories from one
byte-identical first request), so "pass every repeat" mostly measures that variation.

**The change**: rule `dev` (now the default). A candidate is kept if at least one outcome is significantly better
on the dev seeds (exact McNemar, p < 0.05), none is significantly worse, and fixed >= broken summed over
outcomes. The repeats on the targeted seeds are still run and logged as a pass rate. Testing five outcomes at
p < 0.05 makes a false "better" more likely than 5 %; the eval check below is the guard against that.

**What runs**: `hb tune --rule dev --base-batch ds-tune-flash-it0 --name ds-tune2-flash`, otherwise as round 4
(Flash, `full`, dev seeds 0-19, proposer `deepseek-v4-pro`, `--verify-runs 3`, `--max-iters 4`). Iteration 0 is
round 4's run of the empty profile, reused.

**Afterwards, only if a change was kept**: the final profile against no profile on eval seeds 120-149, never run
before (`ds-flash-full-150`, `ds-flash-full-tuned`), exact McNemar for the binary outcomes. Expected cost about
$1 for the loop and $0.4 for the eval check.
