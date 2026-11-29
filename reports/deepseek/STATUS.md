# DeepSeek cells: run status

- state: **running**
- updated: 2026-11-29 15:45 CST
- code: 29ca832 on main
- spent so far over ds-* batches: $5.542919 of $14 (peak prices, an upper bound)
- eval salt sha256: bd19da6595bd653ec071cda68a4be0b7e529b4a1e4ad3d252671394c4179590e
- plan: [PLAN.md](PLAN.md)

| batch | finished runs |
|---|---|
| ds-flash-h120 | 10 |
| ds-flash-delegate | 0 |
| ds-flash-autohandoff | 0 |

Lanes: flash-h120|flash-delegate@0-10|flash-delegate@10-20|flash-autohandoff@0-10|flash-autohandoff@10-20

## Last 40 log lines

```
FAIL ds-flash-ts-prefix-llm-rich-h120-eval009  end=horizon  onset excursion@75  failed=time_in_band,alarms_acked_in_time,no_lost_control,report_matches_truth
0/10 runs succeeded, $0.5719 spent
[11-29 15:26:48] cell ds-flash-ts-prefix finished
FAIL ds-flash-ts-suffix-llm-rich-h120-eval009  end=horizon  onset excursion@51  failed=alarms_acked_in_time,no_lost_control,report_matches_truth
0/10 runs succeeded, $0.1431 spent
[11-29 15:26:48] cell ds-flash-ts-suffix finished
FAIL ds-flash-tool-shuffle-llm-rich-h120-eval009  end=horizon  in control  failed=time_in_band,alarms_acked_in_time,report_matches_truth
0/10 runs succeeded, $0.5158 spent
[11-29 15:27:09] cell ds-flash-tool-shuffle finished
/Users/ju.l/code/horizon-bench/src/horizon_bench/report.py:309: UserWarning: Tight layout not applied. The left and right margins cannot be made large enough to accommodate all Axes decorations.
  fig.tight_layout()
[11-29 15:27:51] pushed: DeepSeek cells: done ($5.500048 spent)
[11-29 15:27:51] ==== done ====
[11-29 15:45:07] ==== DeepSeek cells start (f88f65c on main), cap $14 ====
DeepSeek /models: HTTP 200
[11-29 15:45:10] spent before this start: $5.521235
[11-29 15:45:13] pushed: DeepSeek cells: plan and status
FAIL ds-smoke-29ca832-flash-llm-rich-h10-dev000  end=horizon  in control  failed=report_matches_truth
0/1 runs succeeded, $0.0007 spent
ok   ds-smoke-29ca832-think-llm-rich-h10-dev000  end=finished  in control  failed=-
1/1 runs succeeded, $0.0015 spent
FAIL ds-smoke-29ca832-pro-llm-rich-h6-dev000  end=horizon  in control  failed=report_matches_truth
0/1 runs succeeded, $0.0011 spent
flash: thinking sent ['disabled', 'disabled'], reasoning tokens per call [None, None]
think: thinking sent ['enabled', 'enabled', 'enabled', 'enabled'], reasoning tokens per call [120, 253, 68, 15]
pro: thinking sent ['disabled', 'disabled'], reasoning tokens per call [None, None]
2/2 model requests rebuilt exactly from 15 events
4/4 model requests rebuilt exactly from 19 events
2/2 model requests rebuilt exactly from 11 events
[11-29 15:45:29] smoke runs passed; spent $5.524558
[11-29 15:45:29] lane started (pid 5363): flash-h120
[11-29 15:45:29] cell ds-flash-h120 starts: --model deepseek-flash --thinking disabled --horizon 120 --split eval --seeds 20
[11-29 15:45:34] lane started (pid 5369): flash-delegate@0-10
[11-29 15:45:34] cell ds-flash-delegate@0-10 starts: --model deepseek-flash --thinking disabled --horizon 120 --split eval --seeds 20 --variant delegate --seeds 10 --seed-from 0
[11-29 15:45:40] lane started (pid 5375): flash-delegate@10-20
[11-29 15:45:40] cell ds-flash-delegate@10-20 starts: --model deepseek-flash --thinking disabled --horizon 120 --split eval --seeds 20 --variant delegate --seeds 20 --seed-from 10
[11-29 15:45:45] lane started (pid 5382): flash-autohandoff@0-10
[11-29 15:45:45] cell ds-flash-autohandoff@0-10 starts: --model deepseek-flash --thinking disabled --horizon 120 --split eval --seeds 20 --variant auto_handoff --seeds 10 --seed-from 0
[11-29 15:45:50] cell ds-flash-autohandoff@10-20 starts: --model deepseek-flash --thinking disabled --horizon 120 --split eval --seeds 20 --variant auto_handoff --seeds 20 --seed-from 10
[11-29 15:45:50] lane started (pid 5388): flash-autohandoff@10-20
```
