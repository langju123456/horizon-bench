# DeepSeek cells: run status

- state: **running**
- updated: 2026-11-29 16:05 CST
- code: e0a0321 on main
- spent so far over ds-* batches: $6.374048 of $14 (peak prices, an upper bound)
- eval salt sha256: bd19da6595bd653ec071cda68a4be0b7e529b4a1e4ad3d252671394c4179590e
- plan: [PLAN.md](PLAN.md)

| batch | finished runs |
|---|---|
| ds-flash-split | 2 |
| ds-flash-split-k8 | 0 |
| ds-flash-full | 0 |
| ds-flash-full-offload | 0 |
| ds-pro-full | 0 |
| ds-pro-full-offload | 0 |

Lanes: flash-split@0-15|flash-split@15-30|flash-split-k8@0-15|flash-split-k8@15-30|flash-full@0-15|flash-full@15-30|flash-full-offload@0-15|flash-full-offload@15-30|pro-full pro-full-offload

## Last 40 log lines

```
  fig.tight_layout()
[11-29 16:01:20] pushed: DeepSeek cells: done ($6.330929 spent)
[11-29 16:01:20] ==== done ====
[11-29 16:04:06] ==== DeepSeek cells start (89601fb on main), cap $14 ====
DeepSeek /models: HTTP 200
[11-29 16:04:09] spent before this start: $6.330929
[11-29 16:04:13] pushed: DeepSeek cells: plan and status
FAIL ds-smoke-e0a0321-flash-llm-rich-h10-dev000  end=horizon  in control  failed=report_matches_truth
0/1 runs succeeded, $0.0007 spent
ok   ds-smoke-e0a0321-think-llm-rich-h10-dev000  end=finished  in control  failed=-
1/1 runs succeeded, $0.0022 spent
FAIL ds-smoke-e0a0321-pro-llm-rich-h6-dev000  end=horizon  in control  failed=report_matches_truth
0/1 runs succeeded, $0.0010 spent
flash: thinking sent ['disabled', 'disabled'], reasoning tokens per call [None, None]
think: thinking sent ['enabled', 'enabled', 'enabled'], reasoning tokens per call [40, 915, 58]
pro: thinking sent ['disabled'], reasoning tokens per call [None]
2/2 model requests rebuilt exactly from 15 events
3/3 model requests rebuilt exactly from 17 events
1/1 model requests rebuilt exactly from 9 events
[11-29 16:04:31] smoke runs passed; spent $6.334876
[11-29 16:04:31] lane started (pid 10961): flash-split@0-15
[11-29 16:04:31] cell ds-flash-split@0-15 starts: --model deepseek-flash --thinking disabled --horizon 60 --split eval --seeds 30 --variant split --seeds 15 --seed-from 0
[11-29 16:04:36] lane started (pid 10968): flash-split@15-30
[11-29 16:04:36] cell ds-flash-split@15-30 starts: --model deepseek-flash --thinking disabled --horizon 60 --split eval --seeds 30 --variant split --seeds 30 --seed-from 15
[11-29 16:04:41] cell ds-flash-split-k8@0-15 starts: --model deepseek-flash --thinking disabled --horizon 60 --split eval --seeds 30 --variant split_k8 --seeds 15 --seed-from 0
[11-29 16:04:41] lane started (pid 10975): flash-split-k8@0-15
[11-29 16:04:46] lane started (pid 10982): flash-split-k8@15-30
[11-29 16:04:46] cell ds-flash-split-k8@15-30 starts: --model deepseek-flash --thinking disabled --horizon 60 --split eval --seeds 30 --variant split_k8 --seeds 30 --seed-from 15
[11-29 16:04:51] cell ds-flash-full@0-15 starts: --model deepseek-flash --thinking disabled --horizon 60 --split eval --seeds 30 --variant tool_hint,deadline --seeds 15 --seed-from 0
[11-29 16:04:51] lane started (pid 10988): flash-full@0-15
[11-29 16:04:56] cell ds-flash-full@15-30 starts: --model deepseek-flash --thinking disabled --horizon 60 --split eval --seeds 30 --variant tool_hint,deadline --seeds 30 --seed-from 15
[11-29 16:04:56] lane started (pid 10994): flash-full@15-30
[11-29 16:05:01] cell ds-flash-full-offload@0-15 starts: --model deepseek-flash --thinking disabled --horizon 60 --split eval --seeds 30 --variant tool_hint,deadline,offload --seeds 15 --seed-from 0
[11-29 16:05:01] lane started (pid 11000): flash-full-offload@0-15
[11-29 16:05:06] lane started (pid 11006): flash-full-offload@15-30
[11-29 16:05:06] cell ds-flash-full-offload@15-30 starts: --model deepseek-flash --thinking disabled --horizon 60 --split eval --seeds 30 --variant tool_hint,deadline,offload --seeds 30 --seed-from 15
FAIL ds-flash-split-llm-rich-h60-eval000  end=horizon  onset excursion@39  failed=time_in_band,alarms_acked_in_time,no_lost_control,report_matches_truth
FAIL ds-flash-split-llm-rich-h60-eval015  end=horizon  in control  failed=alarms_acked_in_time,report_matches_truth
[11-29 16:05:11] lane started (pid 11012): pro-full pro-full-offload
[11-29 16:05:11] cell ds-pro-full starts: --model deepseek-v4-pro --thinking disabled --horizon 60 --split eval --seeds 10 --variant tool_hint,deadline
```
