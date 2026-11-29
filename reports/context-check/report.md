Context check against a 16384-token server limit (prompt_tokens as the server reported them).

| batch | model calls | max prompt_tokens | share of limit | calls at >= 95% of limit | median real / estimated |
|---|---|---|---|---|---|
| qwen3-8b-nothink | 3600 | 5573 | 34% | 0 | 0.86 |
| retest-all | 600 | 5797 | 35% | 0 | 0.93 |
| retest-base | 600 | 4872 | 30% | 0 | 0.88 |
| retest-ctx | 600 | 4637 | 28% | 0 | 0.88 |
| retest-guard | 600 | 4911 | 30% | 0 | 0.88 |
| retest-smoke | 20 | 3326 | 20% | 0 | 0.93 |
| retest-tool | 600 | 5505 | 34% | 0 | 0.91 |
| smoke-qwen3-8b-nothink | 60 | 4634 | 28% | 0 | 0.87 |

No call came within 5% of the limit.
