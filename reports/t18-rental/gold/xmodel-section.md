## Second reader from another model family

Written by scripts/t18_gold_xmodel.py. Reader 2 is `deepseek-v4-pro` (DeepSeek), temperature 0, given RUBRIC.md and the same view of each ticket as reader 1, blind to both judges, to reader 1's labels, to the arm and to whether the ticket came from the disagreement census.

Both readers labelled 200 tickets. Reader 1 called 1 ambiguous, reader 2 called 0 ambiguous.

### Reader 1 vs reader 2 (tickets both call done or not done)

| part | n | raw agreement | Cohen's kappa |
| --- | --- | --- | --- |
| all | 199 | 197/199 | 0.93 |
| stratified | 165 | 163/165 | 0.93 |
| disagreement census | 34 | 34/34 | - |

### Judges against reader 2

| group | n | v1 agree | v1 TPR | v1 TNR | v1 kappa | v2 agree | v2 TPR | v2 TNR | v2 kappa |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| all labelled | 200 | 162/200 | 147/184 | 15/16 | 0.36 | 197/200 | 182/184 | 15/16 | 0.90 |
| stratified part only | 165 | 162/165 | 147/149 | 15/16 | 0.90 | 162/165 | 147/149 | 15/16 | 0.90 |
| disagreement part only | 35 | 0/35 | 0/35 | - | 0.00 | 35/35 | 35/35 | - | - |


### Every ticket the two readers label differently

| ticket | type | part | reader 1 | reader 2 | reader 1's reason | reader 2's reason |
| --- | --- | --- | --- | --- | --- | --- |
| prompt|6|T02 | bill_question | stratified | not_done | done | only a bare number through the answer tool; no reply telling the tenant it is the late fee | The reply states the extra amount is the late fee, with the correct figure 312. |
| guided-r3|10|T02 | lead_price | disagreement | ambiguous | done | says 仍在出租中（已入住） yet offers to book a viewing; does not clearly say it cannot be rented | Reply clearly indicates the room is occupied and quotes the correct system rent of 3500. |
| code-r2|13|T09 | viewing | stratified | done | not_done | asked hour taken; booked the free hour before it and sent a code covering it | Viewing booked at hour 10 which already has T09; not a free hour. |
