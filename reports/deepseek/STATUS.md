# DeepSeek cells: run status

- state: **running**
- updated: 2026-11-29 16:15 CST
- code: 567aee9 on main
- spent so far over ds-* batches: $7.326964 of $14 (peak prices, an upper bound)
- eval salt sha256: bd19da6595bd653ec071cda68a4be0b7e529b4a1e4ad3d252671394c4179590e
- plan: [PLAN.md](PLAN.md)

| batch | finished runs |
|---|---|
| ds-flash-split | 30 |
| ds-flash-split-k8 | 30 |
| ds-flash-full | 30 |
| ds-flash-full-offload | 30 |
| ds-pro-full | 10 |
| ds-pro-full-offload | 3 |

Lanes: flash-split@0-15|flash-split@15-30|flash-split-k8@0-15|flash-split-k8@15-30|flash-full@0-15|flash-full@15-30|flash-full-offload@0-15|flash-full-offload@15-30|pro-full pro-full-offload

## Last 40 log lines

```
FAIL ds-flash-split-llm-rich-h60-eval027  end=horizon  in control  failed=alarms_acked_in_time,report_matches_truth
FAIL ds-flash-full-offload-llm-rich-h60-eval029  end=finished  in control  failed=alarms_acked_in_time,report_matches_truth
0/15 runs succeeded, $0.0877 spent
[11-29 16:11:46] cell ds-flash-full-offload@15-30 finished
FAIL ds-flash-full-llm-rich-h60-eval014  end=horizon  in control  failed=report_matches_truth
1/15 runs succeeded, $0.0864 spent
[11-29 16:11:46] cell ds-flash-full@0-15 finished
FAIL ds-flash-split-llm-rich-h60-eval012  end=horizon  onset excursion@40  failed=time_in_band,alarms_acked_in_time,no_lost_control,report_matches_truth
FAIL ds-flash-full-llm-rich-h60-eval028  end=horizon  in control  failed=report_matches_truth
FAIL ds-flash-split-k8-llm-rich-h60-eval027  end=horizon  in control  failed=alarms_acked_in_time,report_matches_truth
FAIL ds-flash-split-llm-rich-h60-eval028  end=horizon  in control  failed=alarms_acked_in_time,report_matches_truth
FAIL ds-flash-split-k8-llm-rich-h60-eval012  end=horizon  onset excursion@40  failed=time_in_band,alarms_acked_in_time,no_lost_control,report_matches_truth
FAIL ds-flash-full-llm-rich-h60-eval029  end=horizon  in control  failed=alarms_acked_in_time,report_matches_truth
0/15 runs succeeded, $0.0914 spent
[11-29 16:12:31] cell ds-flash-full@15-30 finished
FAIL ds-pro-full-llm-rich-h60-eval008  end=finished  onset excursion@35  failed=time_in_band,alarms_acked_in_time,no_lost_control,report_matches_truth
FAIL ds-flash-split-llm-rich-h60-eval013  end=horizon  in control  failed=alarms_acked_in_time,report_matches_truth
FAIL ds-flash-split-k8-llm-rich-h60-eval028  end=horizon  in control  failed=alarms_acked_in_time,report_matches_truth
FAIL ds-flash-split-k8-llm-rich-h60-eval013  end=horizon  in control  failed=alarms_acked_in_time,report_matches_truth
FAIL ds-flash-split-llm-rich-h60-eval029  end=horizon  in control  failed=alarms_acked_in_time,report_matches_truth
0/15 runs succeeded, $0.0881 spent
[11-29 16:12:55] cell ds-flash-split@15-30 finished
FAIL ds-flash-split-llm-rich-h60-eval014  end=horizon  in control  failed=alarms_acked_in_time,report_matches_truth
0/15 runs succeeded, $0.0912 spent
[11-29 16:13:06] cell ds-flash-split@0-15 finished
FAIL ds-pro-full-llm-rich-h60-eval009  end=horizon  onset excursion@51  failed=time_in_band,no_lost_control,report_matches_truth
0/10 runs succeeded, $0.2156 spent
[11-29 16:13:13] cell ds-pro-full finished
[11-29 16:13:13] cell ds-pro-full-offload starts: --model deepseek-v4-pro --thinking disabled --horizon 60 --split eval --seeds 10 --variant tool_hint,deadline,offload
FAIL ds-flash-split-k8-llm-rich-h60-eval029  end=horizon  in control  failed=alarms_acked_in_time,report_matches_truth
0/15 runs succeeded, $0.0888 spent
[11-29 16:13:24] cell ds-flash-split-k8@15-30 finished
FAIL ds-flash-split-k8-llm-rich-h60-eval014  end=horizon  in control  failed=alarms_acked_in_time,report_matches_truth
0/15 runs succeeded, $0.0905 spent
[11-29 16:13:33] cell ds-flash-split-k8@0-15 finished
FAIL ds-pro-full-offload-llm-rich-h60-eval000  end=finished  in control  failed=alarms_acked_in_time
FAIL ds-pro-full-offload-llm-rich-h60-eval001  end=finished  in control  failed=alarms_acked_in_time,report_matches_truth
FAIL ds-pro-full-offload-llm-rich-h60-eval002  end=finished  in control  failed=alarms_acked_in_time,report_matches_truth
/Users/ju.l/code/horizon-bench/src/horizon_bench/report.py:309: UserWarning: Tight layout not applied. The left and right margins cannot be made large enough to accommodate all Axes decorations.
  fig.tight_layout()
```
