# DeepSeek cells: run status

- state: **done**
- updated: 2026-11-29 11:52 CST
- code: c47276d on main
- spent so far over ds-* batches: $1.893772 of $14 (peak prices, an upper bound)
- eval salt sha256: bd19da6595bd653ec071cda68a4be0b7e529b4a1e4ad3d252671394c4179590e
- plan: [PLAN.md](PLAN.md)

| batch | finished runs |
|---|---|
| ds-flash-h60 | 30 |
| ds-flash-guard | 30 |
| ds-flash-tool | 30 |
| ds-flash-h120 | 10 |
| ds-flash-keep24 | 10 |
| ds-flash-keep8 | 10 |
| ds-flash-handoff | 2 |
| ds-flash-think | 10 |
| ds-pro-h60 | 10 |

All lanes finished. Comparisons: model-qwen-h60.md, model-qwen-h120.md, flash-h60-arms.md, context-trim.md; report: report.md

## Last 40 log lines

```
ok   ds-flash-handoff-annual_handoff-handoff_full-llm-rich-h12-dev000  end=finished  in control  failed=-
ok   ds-flash-handoff-annual_handoff-handoff_full-llm-rich-h12-dev001  end=finished  in control  failed=-
2/2 runs succeeded, $0.0019 spent
[11-29 11:41:30] cell ds-flash-handoff finished
FAIL ds-flash-tool-llm-rich-h60-eval004  end=horizon  in control  failed=report_matches_truth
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
```
