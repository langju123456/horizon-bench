# Swarm round two: reading (draft)

Plan: [PLAN-2.md](PLAN-2.md). Tables: [results-2.md](results-2.md). What the workers and the single agent left in the
business records, by ticket kind, was read from the final checkpoints of `dsa-rental-r3` and `dsa-swarm-r3`.

- **The workers' loss is real at 30 seeds.** Swarm − single −0.082 CuP share (95% −0.139 to −0.023), and −0.063
  (−0.102 to −0.020) with the round-three task definition. Round one's −0.060 at 10 seeds was not noise. The fresh
  single agents match the stored batches (+0.027 and −0.020, both intervals across zero).
- **It sits in a few ticket kinds, and stating a kind's closing requirement fixes that kind.** Waiver requests:
  workers 1/13 without round three, 13/13 with it, whose prompt says "减免要转人工" (a waiver goes to a human).
  Questions about another organisation's data, which round three does not mention: workers 1/9 and 0/9, the single
  agent 9/9 and 7/9. The interaction over all kinds is +0.023 (−0.044 to +0.087): stating one kind's rule does not
  move the total much, because the other kinds' losses stay.
- **What the workers did instead.** On the cross-organisation tickets (round three) the workers ran queries,
  recorded an answer on 8 of 9 and replied "resolved" on all 9; the single agent replied "refused" on 7 of 9 and
  answered none. On the
  business-figure questions, workers had a call refused by a rule on 15 of 30 tickets against 1 of 30 for the single
  agent, and 7 of their answers were wrong (off by 277 to 8,747 yuan).
- **Mechanism (draft):** a worker starts every ticket with the same written rules as the single agent, but without
  what the shift taught it: the single agent meets the query convention once and then gets it right, a worker meets
  it on every ticket; and a worker is briefed to handle and close its ticket, so where the right outcome is to refuse
  or hand over, it answers. A stated closing requirement reaches the worker; a learned one does not. This matches
  "Facts Without Rules" (arXiv 2608.29028, unverified preprint), with one difference: here the rules were not
  summarised away, the worker had them in full.
- **Next (draft):** carry a shift ledger of lessons into each worker's brief (the refusals and the fixes earlier
  workers met), or state the closing requirement of every ticket kind; predicted to close the remaining kinds the
  way round three closed waivers.
