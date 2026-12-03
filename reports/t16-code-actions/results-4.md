# T16 round four: calls per program (results)

Plan: [PLAN-4.md](PLAN-4.md). Tables: [k-vs-k10.md](k-vs-k10.md), [k-vs-json.md](k-vs-json.md), and the repeats
[json-repeat.md](json-repeat.md), [k10-repeat.md](k10-repeat.md). Flash, thinking disabled, horizon 60,
`tool_hint,deadline`, eval seeds 150-179, all four cells run on 2026-12-03.

| cell | plant steps per model call | late-alarm share | called finish | report correct | kept control | time in band | USD per run |
|---|---|---|---|---|---|---|---|
| JSON (`dsa-json`) | 2.93 | 0.17 | 12/30 | 5/30 | 19/30 | 0.893 | 0.0060 |
| code, K = 10 (`dsa-code-k10`) | 4.07 | 0.38 | 9/30 | 4/30 | 16/30 | 0.863 | 0.0048 |
| code, K = 3 (`dsa-code-k3`) | 2.25 | 0.13 | 19/30 | 5/30 | 15/30 | 0.908 | 0.0069 |
| code, K = 1 (`dsa-code-k1`) | 1.02 | 0.25 | 26/30 | 16/30 | 21/30 | 0.936 | 0.0124 |

## Reading (draft)

- **The repeats hold.** Fresh JSON and K = 10 runs land where round three's did (late alarms 0.17 against 0.15;
  0.38 against 0.33; no outcome moves at p < 0.05), so the cells below compare like with like.
- **Capping a program at three calls removes the late-alarm gap.** K = 3 against K = 10: late alarms 0.38 -> 0.13
  (-0.25, 95% -0.35 to -0.16), called finish 9 -> 19/30 (p = 0.021), time in band +0.046 (+0.003 to +0.089).
  Against JSON it is level on late alarms (0.13 against 0.17, -0.04, -0.15 to +0.07). The gap round three left was
  how long a program ran before the model looked again, not the code format.
- **One call per model turn is the best on the report, at twice the cost.** K = 1 against JSON: called finish
  12 -> 26/30 (p = 0.003), report correct 5 -> 16/30 (p = 0.003), time in band +0.042 (+0.008 to +0.077), at
  $0.0124 against $0.0060 per run. This matches the DeepSeek round's JSON result with one call per reply (13 -> 26/30
  called finish): the lever is calls per model turn, whichever format carries them.
- **Not monotonic everywhere.** K = 1's late-alarm share (0.25) is not below K = 3's (0.13); the interval against
  JSON includes zero (+0.08, -0.04 to +0.20). The prediction "K = 1 at or below JSON on late alarms" is not met.
- **What it means for the harness (draft):** on a plant that changes every step, bound how many actions a model
  commits to before it sees a result: about three per turn keeps late alarms at JSON's level for 16 % more than JSON;
  one per turn buys the report at twice JSON's cost. The cost advantage published for code actions (round one, -20 %)
  only exists while programs are long, which is exactly when they act blind.
