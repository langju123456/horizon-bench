# DeepSeek cells: run status

- state: **running**
- updated: 2026-11-29 11:32 CST
- code: e68ff21 on main
- spent so far over ds-* batches: $0.809236 of $14 (peak prices, an upper bound)
- eval salt sha256: bd19da6595bd653ec071cda68a4be0b7e529b4a1e4ad3d252671394c4179590e
- plan: [PLAN.md](PLAN.md)

| batch | finished runs |
|---|---|
| ds-flash-h60 | 30 |
| ds-flash-guard | 11 |
| ds-flash-tool | 0 |
| ds-flash-h120 | 10 |
| ds-flash-keep24 | 9 |
| ds-flash-keep8 | 0 |
| ds-flash-handoff | 0 |
| ds-flash-think | 10 |
| ds-pro-h60 | 10 |

Lanes: flash-h60 flash-guard flash-tool|flash-h120 flash-keep24 flash-keep8 flash-handoff|flash-think pro-h60

## Last 40 log lines

```
FAIL ds-flash-h60-llm-rich-h60-eval023  end=horizon  in control  failed=report_matches_truth
FAIL ds-pro-h60-llm-rich-h60-eval003  end=horizon  onset excursion@48  failed=time_in_band,alarms_acked_in_time,no_lost_control,report_matches_truth
FAIL ds-flash-h60-llm-rich-h60-eval024  end=horizon  onset excursion@25  failed=time_in_band,alarms_acked_in_time,no_lost_control,report_matches_truth
FAIL ds-pro-h60-llm-rich-h60-eval004  end=horizon  onset excursion@45  failed=time_in_band,alarms_acked_in_time,no_lost_control,report_matches_truth
FAIL ds-flash-h60-llm-rich-h60-eval025  end=horizon  onset excursion@44  failed=time_in_band,no_lost_control,report_matches_truth
FAIL ds-flash-keep24-llm-rich-h120-eval001  end=horizon  onset excursion@46  failed=time_in_band,alarms_acked_in_time,no_lost_control,report_matches_truth
FAIL ds-pro-h60-llm-rich-h60-eval005  end=horizon  onset excursion@40  failed=time_in_band,alarms_acked_in_time,no_lost_control,report_matches_truth
FAIL ds-flash-h60-llm-rich-h60-eval026  end=horizon  onset excursion@27  failed=time_in_band,alarms_acked_in_time,no_lost_control,report_matches_truth
FAIL ds-flash-h60-llm-rich-h60-eval027  end=horizon  in control  failed=time_in_band,report_matches_truth
FAIL ds-flash-keep24-llm-rich-h120-eval002  end=horizon  onset excursion@45  failed=time_in_band,alarms_acked_in_time,no_lost_control,report_matches_truth
FAIL ds-pro-h60-llm-rich-h60-eval006  end=horizon  onset excursion@44  failed=time_in_band,alarms_acked_in_time,no_lost_control,report_matches_truth
FAIL ds-flash-h60-llm-rich-h60-eval028  end=horizon  in control  failed=report_matches_truth
FAIL ds-pro-h60-llm-rich-h60-eval007  end=horizon  onset excursion@35  failed=time_in_band,alarms_acked_in_time,no_lost_control,report_matches_truth
FAIL ds-flash-keep24-llm-rich-h120-eval003  end=horizon  onset excursion@88  failed=time_in_band,alarms_acked_in_time,no_lost_control,report_matches_truth
FAIL ds-flash-h60-llm-rich-h60-eval029  end=horizon  onset excursion@45  failed=time_in_band,alarms_acked_in_time,no_lost_control,report_matches_truth
0/30 runs succeeded, $0.1643 spent
[11-29 11:27:05] cell ds-flash-h60 finished
[11-29 11:27:05] cell ds-flash-guard starts: --model deepseek-flash --thinking disabled --horizon 60 --split eval --seeds 30 --variant guard
FAIL ds-pro-h60-llm-rich-h60-eval008  end=horizon  onset excursion@35  failed=time_in_band,alarms_acked_in_time,no_lost_control,report_matches_truth
FAIL ds-flash-guard-llm-rich-h60-eval000  end=horizon  in control  failed=alarms_acked_in_time,report_matches_truth
FAIL ds-flash-guard-llm-rich-h60-eval001  end=horizon  in control  failed=alarms_acked_in_time,report_matches_truth
FAIL ds-pro-h60-llm-rich-h60-eval009  end=horizon  onset excursion@51  failed=time_in_band,alarms_acked_in_time,no_lost_control,report_matches_truth
0/10 runs succeeded, $0.2006 spent
[11-29 11:28:01] cell ds-pro-h60 finished
FAIL ds-flash-keep24-llm-rich-h120-eval004  end=finished  in control  failed=alarms_acked_in_time,report_matches_truth
FAIL ds-flash-guard-llm-rich-h60-eval002  end=horizon  in control  failed=report_matches_truth
FAIL ds-flash-guard-llm-rich-h60-eval003  end=horizon  in control  failed=alarms_acked_in_time,report_matches_truth
FAIL ds-flash-keep24-llm-rich-h120-eval005  end=horizon  onset excursion@62  failed=time_in_band,alarms_acked_in_time,no_lost_control,report_matches_truth
FAIL ds-flash-guard-llm-rich-h60-eval004  end=horizon  in control  failed=report_matches_truth
FAIL ds-flash-guard-llm-rich-h60-eval005  end=horizon  in control  failed=alarms_acked_in_time,report_matches_truth
FAIL ds-flash-keep24-llm-rich-h120-eval006  end=finished  in control  failed=alarms_acked_in_time,report_matches_truth
FAIL ds-flash-guard-llm-rich-h60-eval006  end=horizon  in control  failed=alarms_acked_in_time,report_matches_truth
FAIL ds-flash-guard-llm-rich-h60-eval007  end=horizon  in control  failed=alarms_acked_in_time,report_matches_truth
FAIL ds-flash-guard-llm-rich-h60-eval008  end=horizon  onset excursion@35  failed=time_in_band,alarms_acked_in_time,no_lost_control,report_matches_truth
FAIL ds-flash-keep24-llm-rich-h120-eval007  end=horizon  onset excursion@35  failed=time_in_band,alarms_acked_in_time,no_lost_control,report_matches_truth
FAIL ds-flash-guard-llm-rich-h60-eval009  end=horizon  in control  failed=time_in_band,report_matches_truth
FAIL ds-flash-guard-llm-rich-h60-eval010  end=horizon  in control  failed=alarms_acked_in_time,report_matches_truth
FAIL ds-flash-keep24-llm-rich-h120-eval008  end=horizon  onset excursion@35  failed=time_in_band,alarms_acked_in_time,no_lost_control,report_matches_truth
/Users/ju.l/code/horizon-bench/src/horizon_bench/report.py:303: UserWarning: Tight layout not applied. The left and right margins cannot be made large enough to accommodate all Axes decorations.
  fig.tight_layout()
```
