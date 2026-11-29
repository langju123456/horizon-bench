# DeepSeek cells: run status

- state: **running**
- updated: 2026-11-29 11:11 CST
- code: 6564aa6 on main
- spent so far over ds-* batches: $0.019824 of $14 (peak prices, an upper bound)
- eval salt sha256: bd19da6595bd653ec071cda68a4be0b7e529b4a1e4ad3d252671394c4179590e
- plan: [PLAN.md](PLAN.md)

| batch | finished runs |
|---|---|
| ds-flash-h60 | 0 |
| ds-flash-guard | 0 |
| ds-flash-tool | 0 |
| ds-flash-h120 | 0 |
| ds-flash-keep24 | 0 |
| ds-flash-keep8 | 0 |
| ds-flash-handoff | 0 |
| ds-flash-think | 0 |
| ds-pro-h60 | 0 |

Lanes: flash-h60 flash-guard flash-tool|flash-h120 flash-keep24 flash-keep8 flash-handoff|flash-think pro-h60

## Last 40 log lines

```
[11-29 11:00:42] ==== DeepSeek cells start (1cdeb27 on main), cap $14 ====
DeepSeek /models: HTTP 200
[11-29 11:00:45] spent before this start: $0.001782
[11-29 11:00:48] pushed: DeepSeek cells: plan and status
FAIL ds-smoke-9f33b05-flash-llm-rich-h10-dev000  end=horizon  in control  failed=report_matches_truth
0/1 runs succeeded, $0.0011 spent
FAIL ds-smoke-9f33b05-think-llm-rich-h6-dev000  end=horizon  in control  failed=report_matches_truth
0/1 runs succeeded, $0.0006 spent
FAIL ds-smoke-9f33b05-pro-llm-rich-h6-dev000  end=horizon  in control  failed=report_matches_truth
0/1 runs succeeded, $0.0031 spent
reasoning characters per smoke run: {'flash': 0, 'think': 0, 'pro': 0}
[11-29 11:00:57] FAILED: smoke: the thinking switch did not take effect (see log)
[11-29 11:01:00] pushed: DeepSeek cells: failed at smoke: the thinking switch did not take effect (see log)
[11-29 11:11:19] ==== DeepSeek cells start (2b8a790 on main), cap $14 ====
DeepSeek /models: HTTP 200
[11-29 11:11:22] spent before this start: $0.006542
[11-29 11:11:25] pushed: DeepSeek cells: plan and status
FAIL ds-smoke-6564aa6-flash-llm-rich-h10-dev000  end=horizon  in control  failed=report_matches_truth
0/1 runs succeeded, $0.0006 spent
ok   ds-smoke-6564aa6-think-llm-rich-h10-dev000  end=finished  in control  failed=-
1/1 runs succeeded, $0.0024 spent
FAIL ds-smoke-6564aa6-pro-llm-rich-h6-dev000  end=horizon  in control  failed=report_matches_truth
0/1 runs succeeded, $0.0011 spent
flash: thinking sent ['disabled', 'disabled'], reasoning tokens per call [None, None]
think: thinking sent ['enabled', 'enabled', 'enabled', 'enabled', 'enabled'], reasoning tokens per call [0, 849, 0, 0, 28]
pro: thinking sent ['disabled', 'disabled'], reasoning tokens per call [None, None]
2/2 model requests rebuilt exactly from 15 events
5/5 model requests rebuilt exactly from 21 events
2/2 model requests rebuilt exactly from 11 events
[11-29 11:11:41] smoke runs passed; spent $0.010674
[11-29 11:11:41] lane started (pid 40336): flash-h60 flash-guard flash-tool
[11-29 11:11:41] cell ds-flash-h60 starts: --model deepseek-flash --thinking disabled --horizon 60 --split eval --seeds 30
[11-29 11:11:47] lane started (pid 40345): flash-h120 flash-keep24 flash-keep8 flash-handoff
[11-29 11:11:47] cell ds-flash-h120 starts: --model deepseek-flash --thinking disabled --horizon 120 --split eval --seeds 10
[11-29 11:11:52] lane started (pid 40351): flash-think pro-h60
[11-29 11:11:52] cell ds-flash-think starts: --model deepseek-flash --thinking enabled --max-tokens-per-call 8192 --horizon 60 --split eval --seeds 10
```
