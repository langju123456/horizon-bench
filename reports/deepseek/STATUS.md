# DeepSeek cells: run status

- state: **running**
- updated: 2026-11-29 11:55 CST
- code: b4d908d on main
- spent so far over ds-* batches: $2.018174 of $14 (peak prices, an upper bound)
- eval salt sha256: bd19da6595bd653ec071cda68a4be0b7e529b4a1e4ad3d252671394c4179590e
- plan: [PLAN.md](PLAN.md)

| batch | finished runs |
|---|---|
| ds-flash-h60 | 30 |
| ds-flash-guard | 30 |
| ds-flash-tool | 30 |
| ds-flash-todo | 30 |
| ds-flash-todo-noremind | 19 |
| ds-flash-deadline | 30 |
| ds-flash-h120 | 10 |
| ds-flash-keep24 | 10 |
| ds-flash-keep8 | 10 |
| ds-flash-handoff | 2 |
| ds-flash-one | 10 |
| ds-flash-one-deadline | 21 |
| ds-flash-think | 10 |
| ds-pro-h60 | 10 |
| ds-flash-summary | 0 |
| ds-flash-micro | 0 |
| ds-flash-nocompact | 0 |

Phase: smoke runs

## Last 40 log lines

```
FAIL ds-flash-tool-llm-rich-h60-eval005  end=horizon  in control  failed=alarms_acked_in_time,report_matches_truth
/Users/ju.l/code/horizon-bench/src/horizon_bench/report.py:303: UserWarning: Tight layout not applied. The left and right margins cannot be made large enough to accommodate all Axes decorations.
  fig.tight_layout()
[11-29 11:42:19] pushed: DeepSeek cells: progress ($1.370240 spent)
FAIL ds-flash-tool-llm-rich-h60-eval006  end=horizon  in control  failed=report_matches_truth
FAIL ds-flash-tool-llm-rich-h60-eval007  end=horizon  in control  failed=alarms_acked_in_time,report_matches_truth
FAIL ds-flash-tool-llm-rich-h60-eval008  end=horizon  in control  failed=time_in_band,report_matches_truth
FAIL ds-flash-tool-llm-rich-h60-eval009  end=horizon  in control  failed=report_matches_truth
FAIL ds-flash-tool-llm-rich-h60-eval010  end=horizon  in control  failed=alarms_acked_in_time,report_matches_truth
FAIL ds-flash-tool-llm-rich-h60-eval011  end=horizon  in control  failed=report_matches_truth
FAIL ds-flash-tool-llm-rich-h60-eval012  end=horizon  in control  failed=alarms_acked_in_time,report_matches_truth
FAIL ds-flash-tool-llm-rich-h60-eval013  end=horizon  in control  failed=alarms_acked_in_time,report_matches_truth
FAIL ds-flash-tool-llm-rich-h60-eval014  end=horizon  in control  failed=report_matches_truth
FAIL ds-flash-tool-llm-rich-h60-eval015  end=horizon  in control  failed=report_matches_truth
FAIL ds-flash-tool-llm-rich-h60-eval016  end=horizon  in control  failed=alarms_acked_in_time,report_matches_truth
FAIL ds-flash-tool-llm-rich-h60-eval017  end=horizon  in control  failed=time_in_band,alarms_acked_in_time,report_matches_truth
FAIL ds-flash-tool-llm-rich-h60-eval018  end=horizon  in control  failed=alarms_acked_in_time,report_matches_truth
FAIL ds-flash-tool-llm-rich-h60-eval019  end=horizon  onset excursion@45  failed=time_in_band,no_lost_control,report_matches_truth
FAIL ds-flash-tool-llm-rich-h60-eval020  end=horizon  onset excursion@36  failed=time_in_band,no_lost_control,report_matches_truth
FAIL ds-flash-tool-llm-rich-h60-eval021  end=horizon  onset excursion@43  failed=time_in_band,no_lost_control,report_matches_truth
FAIL ds-flash-tool-llm-rich-h60-eval022  end=horizon  onset excursion@50  failed=time_in_band,no_lost_control,report_matches_truth
FAIL ds-flash-tool-llm-rich-h60-eval023  end=horizon  in control  failed=report_matches_truth
FAIL ds-flash-tool-llm-rich-h60-eval024  end=horizon  in control  failed=time_in_band,report_matches_truth
FAIL ds-flash-tool-llm-rich-h60-eval025  end=horizon  in control  failed=alarms_acked_in_time,report_matches_truth
FAIL ds-flash-tool-llm-rich-h60-eval026  end=horizon  in control  failed=alarms_acked_in_time,report_matches_truth
FAIL ds-flash-tool-llm-rich-h60-eval027  end=horizon  in control  failed=time_in_band,report_matches_truth
FAIL ds-flash-tool-llm-rich-h60-eval028  end=horizon  in control  failed=report_matches_truth
FAIL ds-flash-tool-llm-rich-h60-eval029  end=horizon  in control  failed=report_matches_truth
0/30 runs succeeded, $0.1734 spent
[11-29 11:51:23] cell ds-flash-tool finished
/Users/ju.l/code/horizon-bench/src/horizon_bench/report.py:303: UserWarning: Tight layout not applied. The left and right margins cannot be made large enough to accommodate all Axes decorations.
  fig.tight_layout()
[11-29 11:52:26] pushed: DeepSeek cells: progress ($1.890184 spent)
/Users/ju.l/code/horizon-bench/src/horizon_bench/report.py:303: UserWarning: Tight layout not applied. The left and right margins cannot be made large enough to accommodate all Axes decorations.
  fig.tight_layout()
[11-29 11:52:32] pushed: DeepSeek cells: done ($1.894085 spent)
[11-29 11:52:32] ==== done ====
[11-29 11:55:39] ==== DeepSeek cells start (b4d908d on main), cap $14 ====
DeepSeek /models: HTTP 200
[11-29 11:55:42] spent before this start: $2.018049
```
