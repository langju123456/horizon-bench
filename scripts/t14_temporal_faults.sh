#!/bin/bash
# T14 backend B: every fault scenario on Temporal, one after another (reports/t14-runtime/PLAN.md).
# Needs the Temporal CLI on PATH (`brew install temporal`) and `pip install -e '.[temporal]'`.
set -u
cd "$(dirname "$0")/.."
OUT=${OUT:-reports/t14-runtime/temporal}
for s in ${SCENARIOS:-F0 F1 F2 F3 F3n F4 F5 F6}; do
  .venv/bin/python -m horizon_bench.runtime_temporal.driver --scenario "$s" --tasks "${TASKS:-300}" --out "$OUT" \
    --deadline "${DEADLINE:-420}" || echo "scenario $s failed"
done
