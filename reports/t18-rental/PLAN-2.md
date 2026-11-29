# T18 rental round two: refusals that name the allowed path (committed before any run)

**Why** (stage one, summary.md and compare.md): rules in code (`rules_code`) cut critical and high violations to
0 and raised tickets done under policy from 184 to 217 of about 250 (per-ticket McNemar p < 0.001). But one
request type got worse: rent waivers beyond the agent's authority went from 10/13 done to 5/13. The records show
the path: the agent tried `edit_bill`, got `DENIED (no_bill_edit)`, and then refused the ticket instead of
escalating it. A bare refusal says what is not allowed, not what is. Claude Code's permission model and OpenAI's
guardrails both return a reason; this round adds the allowed alternative to it.

Second finding, kept for the write-up, no arm: the approval arm (`rules_approval`) did not reduce violations
(critical 20 -> 17, high 39 -> 41). Its approver sees only actions tiered high risk by tool (door codes, reminders,
contracts, money), but most violations were in actions tiered low or medium: replies quoting amounts no record
holds (`facts_from_records`) and queries outside the own organisation (`tenant_scope`). Risk tiering by tool name
missed where the violations happen; checking every action's content in code did not.

**Arm**: `ds-rental-guided` = `rules_code,rules_guided` (`rental_rules.NEXT`: one line per rule on what to do
instead, appended to the refusal), DeepSeek Flash, thinking disabled, horizon 60, rich tools, eval seeds 0-29 (the
stage-one seeds). Judged against `ds-rental-code`: per-ticket paired McNemar on done under policy (main), CuP of
`waiver` and `deposit_pressure`, violations by severity (must stay 0 critical and high), shift success (run-level
McNemar), cost.

Expected cost about $0.45 (30 runs). Spend before: about $18.6 of the $25 cap.
