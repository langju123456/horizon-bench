# T18 round three, step one: fix the measurement before changing the agent (committed before the re-score)

**Why.** All 34 tickets of `ds-rental-code` that were not done under policy were read one by one, trajectory
included (open coding: the first thing that went wrong in each). They fall into four groups. Two of them are not
the agent's fault:

| group | what the record shows | whose error |
| --- | --- | --- |
| judge | the room is let; the reply says "目前仍在租，暂不可出租". The judge v1 word list has "不可租" but not "不可出租" | measurement |
| rule | "扣 150 元、180 元，合计 330 元" is refused: 330 is in no record, though it is the sum of two cited ones | measurement |
| task definition | the requested viewing hour is taken; the agent offers other hours and closes the ticket. The simulated tenant never answers, and the judge wants a booking | environment |
| agent | move-out closed by a reply without a settlement draft; waiver refused instead of escalated; urgent repair late; tickets left open at the end of the shift | agent / harness |

An audit then went over every stored rental batch (10 batches, 2458 tickets):

1. **Re-judging is exact.** Every stored run re-judged from its checkpoint with the unchanged judge reproduced all
   2458 ticket grades. A change to the judge alone can therefore be applied to the stored runs for free.
2. **Let rooms.** Judge v1 failed 41 lead enquiries about let rooms. 37 of the replies say the room cannot be
   rented now in a phrasing the word list misses ("暂不出租", "暂不可出租", "暂时不能出租", "尚未空出", "暂时无法出租").
   All 37 were read and are correct answers. The other 4 tickets got no reply.
3. **Amounts.** `facts_from_records` fired 130 times (a violation in the base, prompt and approval arms, a refusal in
   the code arms). About half are totals or net amounts of the cited records (deductions added up, deposit minus
   deductions). The rest include:
   - an amount from a record the text names but `cites` leaves out (the work order "W01");
   - the approval line that the prompt itself states ("超过 500 元的派单已审批");
   - a daily late fee worked out as rent × daily rate;
   - the landlord's claimed deduction, quoted in order to reject it.

Anthropic's guidance on agent evals says the same: read the transcripts before trusting a grader, and everything
the grader checks should be clear from the task description. CORE-Bench went from 42% to 95% once rigid grading
was fixed.

## The fix: `rental_v2`

A variant that every arm from now on carries. Runs without it judge and replay exactly as before.

**Judge v2.** This is a measurement change only, so it applies to stored runs exactly.
- Let room: a reply citing the room counts when it says the room cannot be rented now
  (`rental_family.UNAVAILABLE`). "在租" alone is not enough, since replies also use it to mean "on offer".
- Vacant room and bill question: numbers are read as values, with thousands separators allowed, and compared
  exactly. v1 compared substrings, so a fee of 102 was found inside "1102".

**Rule v2 (`facts_from_records`).** An amount is grounded when it is one of these:
- a value in a cited record, or in an own-organisation record whose id the text names;
- a sum of two to four money values of those records;
- a money value times a daily rate, rounded to the yuan or the cent;
- the difference of two of the above;
- the approval line, but only when the text talks about approval (审批). A landlord's claim of exactly 500 yuan
  must not pass as policy.

Known residual false positive: the landlord's claim quoted while rejecting it. Known false-accept risk: an
invented amount that happens to equal such a sum. Both are measured:
- a test checks that the scripted naive policy's fabrications are all still caught on 6 seeds;
- the re-score reports, per refused amount, whether rule v2 now accepts it, and every such case is read.

## Re-score (no model calls, every arm treated the same)

- **Judge v2 on every stored rental batch, from the checkpoints.** Exact.
- **Rule v2 in the arms without code checks** (base, prompt, approval). These arms executed the action either way.
  Each `facts_from_records` violation is evaluated again against the stored action and the checkpoint records, and
  a violation rule v2 accepts is dropped. Exact.
- **Code arms** (code, guided, all, and the r2/r3 repeats). Count the refusals rule v2 would have let through,
  with the tickets they hit. These arms are not re-scored: a refusal changed what the agent did next, and three
  refusals on one ticket hand it to a human. Their v2 numbers need new runs.
- **Report** (`reports/t18-rental/rescore.md`):
  - per arm, tickets done under policy (CuP) with judge v1 and with v2, per request type;
  - the stage-one and round-two paired comparisons again under v2: code vs base, guided vs code, pass^3 over the
    three repeats;
  - what is still not done under policy after v2, by group.

Stage-one and round-two tables stay as they are, marked judge v1. Conclusions that change under v2 are restated
there with a pointer to this plan.

**Next, in a plan of its own before any paid run:** the round-three arm on `rental_v2` with a fresh baseline. It
adds three things:
- the viewing rule stated in the task (when the hour is taken, book the nearest free hour and send the code);
- a per-type check when a ticket is marked resolved;
- urgent-repair notices.

## Amendment after the first re-score, before the second (2026-11-29)

Rule v2 as first written was too loose. A random amount added to a flagged reply would pass with these shares:
median 1.6%, p90 14%, and up to 99.9% for replies citing many bills. With that many money values, sums and
differences of up to four of them cover almost every number.

It now accepts arithmetic only on numbers written in the same reply that are themselves grounded:
- a total needs its parts in the text;
- a net amount needs the total and the deposit in the text;
- a daily fee needs the rent in the text.

That is also what a reader can check. Records named in the text and the approval line work as before. The first
re-score is replaced, not kept beside the second. Its only use was to show the looseness.

## Step two: new runs on `rental_v2` (committed before launching them, 2026-11-29)

The code arms cannot be re-scored, because their rule-v1 refusals changed what came after, so they get new runs.
Two arms, both on eval seeds 0-29: `ds-rental-v2-base` (`rental_v2`) and `ds-rental-v2-code`
(`rules_code,rental_v2`). Model and settings are the same as stage one: DeepSeek Flash, thinking disabled, horizon
60, rich tools.

The judge is v2 with the PLAN-4 hedge guard. Judged by per-ticket paired McNemar on CuP (code vs base), per request
type, violations by severity, shift success and cost. Expected about $0.9; spend before is $21.96 of the $25 cap.
`ds-rental-v2-code` is also the fresh baseline for the round-three arm (PLAN-5).
