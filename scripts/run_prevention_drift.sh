#!/bin/bash
# Few-shot drift experiment (prevention item 4): qwen3:8b on the local ollama, 5 orders x 20 similar questions x 2 arms.
# MODEL: an ollama model name. `qwen3:8b` runs with ollama's default 4,096-token context, which the 20-turn history
# overflows (the first run, reports/prevention/drift_ctx4096.jsonl, is confounded by that); `hb-qwen3-8b` is the same
# weights with num_ctx 16384 and is the default here.
# Submit:  pueue add -g gpu -l prevention-drift -- caffeinate -i bash scripts/run_prevention_drift.sh
set -euo pipefail
cd "$(dirname "$0")/../apps/repair-e2e"
export PYTHONPATH="$PWD/../../src:$PWD"
PY="${PY:-/Users/ju.l/code/horizon-bench/.venv/bin/python}"
MODEL="${MODEL:-hb-qwen3-8b}"
OUT="${OUT:-../../reports/prevention/drift.jsonl}"
rm -f "$OUT"
E2E_LLM_EXTRA='{"reasoning_effort":"none"}' "$PY" -m eval.drift --model "$MODEL" --orders 5 --tickets 20 --out "$OUT"
