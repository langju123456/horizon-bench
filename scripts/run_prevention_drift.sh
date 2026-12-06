#!/bin/bash
# Few-shot drift experiment (prevention item 4): qwen3:8b on the local ollama, 5 orders x 20 similar questions x 2 arms.
# Submit:  pueue add -g gpu -l prevention-drift -- caffeinate -i bash scripts/run_prevention_drift.sh
set -euo pipefail
cd "$(dirname "$0")/../apps/repair-e2e"
export PYTHONPATH="$PWD/../../src:$PWD"
PY="${PY:-/Users/ju.l/code/horizon-bench/.venv/bin/python}"
OUT="../../reports/prevention/drift.jsonl"
rm -f "$OUT"
E2E_LLM_EXTRA='{"reasoning_effort":"none"}' "$PY" -m eval.drift --model qwen3:8b --orders 5 --tickets 20 --out "$OUT"
