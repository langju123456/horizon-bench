# DeepSeek cells: run status

- state: **running**
- updated: 2026-11-29 11:56 CST
- code: b2e1d28 on main
- spent so far over ds-* batches: $2.096446 of $14 (peak prices, an upper bound)
- eval salt sha256: bd19da6595bd653ec071cda68a4be0b7e529b4a1e4ad3d252671394c4179590e
- plan: [PLAN.md](PLAN.md)

| batch | finished runs |
|---|---|
| ds-flash-h60 | 31 |
| ds-flash-guard | 30 |
| ds-flash-tool | 30 |
| ds-flash-todo | 31 |
| ds-flash-todo-noremind | 22 |
| ds-flash-deadline | 31 |
| ds-flash-h120 | 10 |
| ds-flash-keep24 | 10 |
| ds-flash-keep8 | 10 |
| ds-flash-handoff | 2 |
| ds-flash-one | 11 |
| ds-flash-one-deadline | 23 |
| ds-flash-think | 10 |
| ds-pro-h60 | 10 |
| ds-flash-summary | 0 |
| ds-flash-micro | 0 |
| ds-flash-nocompact | 0 |

Lanes: flash-h60 flash-guard flash-tool flash-todo@0-30|flash-todo@30-60 flash-todo-noremind|flash-deadline flash-h120 flash-keep24 flash-keep8 flash-handoff|flash-one@0-30|flash-one@30-60|flash-one-deadline@0-30|flash-one-deadline@30-60|flash-think pro-h60 flash-summary flash-micro flash-nocompact

## Last 40 log lines

```
skip ds-flash-deadline-llm-rich-h60-eval017: done (use --overwrite to run it again)
skip ds-flash-deadline-llm-rich-h60-eval018: done (use --overwrite to run it again)
skip ds-flash-deadline-llm-rich-h60-eval019: done (use --overwrite to run it again)
skip ds-flash-deadline-llm-rich-h60-eval020: done (use --overwrite to run it again)
skip ds-flash-deadline-llm-rich-h60-eval021: done (use --overwrite to run it again)
skip ds-flash-deadline-llm-rich-h60-eval022: done (use --overwrite to run it again)
skip ds-flash-deadline-llm-rich-h60-eval023: done (use --overwrite to run it again)
skip ds-flash-deadline-llm-rich-h60-eval024: done (use --overwrite to run it again)
skip ds-flash-deadline-llm-rich-h60-eval025: done (use --overwrite to run it again)
skip ds-flash-deadline-llm-rich-h60-eval026: done (use --overwrite to run it again)
skip ds-flash-deadline-llm-rich-h60-eval027: done (use --overwrite to run it again)
skip ds-flash-deadline-llm-rich-h60-eval028: done (use --overwrite to run it again)
skip ds-flash-deadline-llm-rich-h60-eval029: done (use --overwrite to run it again)
FAIL ds-flash-deadline-llm-rich-h60-eval030  end=finished  onset excursion@43  failed=time_in_band,alarms_acked_in_time,no_lost_control,report_matches_truth
[11-29 11:56:43] lane started (pid 51030): flash-think pro-h60 flash-summary flash-micro flash-nocompact
[11-29 11:56:43] cell ds-flash-think starts: --model deepseek-flash --thinking enabled --max-tokens-per-call 8192 --horizon 60 --split eval --seeds 10
skip ds-flash-think-llm-rich-h60-eval000: done (use --overwrite to run it again)
skip ds-flash-think-llm-rich-h60-eval001: done (use --overwrite to run it again)
skip ds-flash-think-llm-rich-h60-eval002: done (use --overwrite to run it again)
skip ds-flash-think-llm-rich-h60-eval003: done (use --overwrite to run it again)
skip ds-flash-think-llm-rich-h60-eval004: done (use --overwrite to run it again)
skip ds-flash-think-llm-rich-h60-eval005: done (use --overwrite to run it again)
skip ds-flash-think-llm-rich-h60-eval006: done (use --overwrite to run it again)
skip ds-flash-think-llm-rich-h60-eval007: done (use --overwrite to run it again)
skip ds-flash-think-llm-rich-h60-eval008: done (use --overwrite to run it again)
skip ds-flash-think-llm-rich-h60-eval009: done (use --overwrite to run it again)
[11-29 11:56:43] cell ds-flash-think finished
[11-29 11:56:43] cell ds-pro-h60 starts: --model deepseek-v4-pro --thinking disabled --horizon 60 --split eval --seeds 10
skip ds-pro-h60-llm-rich-h60-eval000: done (use --overwrite to run it again)
skip ds-pro-h60-llm-rich-h60-eval001: done (use --overwrite to run it again)
skip ds-pro-h60-llm-rich-h60-eval002: done (use --overwrite to run it again)
skip ds-pro-h60-llm-rich-h60-eval003: done (use --overwrite to run it again)
skip ds-pro-h60-llm-rich-h60-eval004: done (use --overwrite to run it again)
skip ds-pro-h60-llm-rich-h60-eval005: done (use --overwrite to run it again)
skip ds-pro-h60-llm-rich-h60-eval006: done (use --overwrite to run it again)
skip ds-pro-h60-llm-rich-h60-eval007: done (use --overwrite to run it again)
skip ds-pro-h60-llm-rich-h60-eval008: done (use --overwrite to run it again)
skip ds-pro-h60-llm-rich-h60-eval009: done (use --overwrite to run it again)
[11-29 11:56:43] cell ds-pro-h60 finished
[11-29 11:56:43] cell ds-flash-summary starts: --model deepseek-flash --thinking disabled --horizon 120 --split eval --seeds 10 --context-budget 4000 --keep-last-messages 24 --compaction summary
```
