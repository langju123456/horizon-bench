#!/bin/bash
# DeepSeek cells on the Mac that holds the qwen3:8b runs (plan: reports/deepseek/PLAN.md). One command, unattended:
#
#   bash ~/code/horizon-bench/scripts/mac_deepseek_run.sh
#
# Needs ~/.horizon-bench/deepseek.key (the API key alone, chmod 600; never in the repo, a log or a command line)
# and ~/.horizon-bench/deepseek-prices.json. It runs the cells in three parallel lanes against one store, under one
# cap over every ds-* batch (hb run --budget-usd --budget-prefix ds-), and every 10 minutes writes reports/deepseek/
# (paired comparisons, report, STATUS.md), commits as Lang Ju and pushes to main.
# Running it again continues: finished runs are skipped and an interrupted run resumes from its checkpoint.
# Overrides: HB_CAP_USD (default 14), HB_SEEDS_MAIN (30), HB_SEEDS_SIDE (10), HB_SEEDS_LEVER (60),
#            HB_LANES="flash-h60 flash-guard|pro-h60" (cells separated by spaces, lanes by "|").
# Written for the stock macOS bash 3.2.

set -uo pipefail

REPO_URL="https://github.com/langju123456/horizon-bench.git"
BRANCH="main"
DIR="${HB_DIR:-$HOME/code/horizon-bench}"
LOG_DIR="$HOME/.horizon-bench"
LOG="$LOG_DIR/deepseek.log"
OUT="reports/deepseek"
KEY_FILE="$LOG_DIR/deepseek.key"
PRICES="$LOG_DIR/deepseek-prices.json"
BASE_URL="https://api.deepseek.com"
PREFIX="ds-"
CAP="${HB_CAP_USD:-25}"
SEEDS_MAIN="${HB_SEEDS_MAIN:-30}"
SEEDS_SIDE="${HB_SEEDS_SIDE:-10}"
SEEDS_LEVER="${HB_SEEDS_LEVER:-60}"  # PLAN-2: indices 0-29 were seen while designing the levers, 30-59 decide
# every cell of reports/deepseek/PLAN.md and PLAN-2.md; a finished run is skipped, so rerunning adds only what is
# missing. cell@LO-HI runs seed indices LO..HI-1 of a cell, so one slow cell can use two lanes.
LANES_SPEC="${HB_LANES:-flash-h60 flash-guard flash-tool flash-todo@0-30|flash-todo@30-60 flash-todo-noremind|flash-deadline flash-h120 flash-keep24 flash-keep8 flash-handoff|flash-one@0-30|flash-one@30-60|flash-one-deadline@0-30|flash-one-deadline@30-60|flash-think pro-h60 flash-summary flash-micro flash-nocompact|flash-ts-prefix|flash-ts-suffix|flash-tool-shuffle|flash-delegate|flash-autohandoff|flash-split|flash-split-k8|flash-full|flash-full-offload|pro-full|pro-full-offload|flash-full-90|flash-full-pf|flash-full-pq|flash-full-120|flash-full-pf2|flash-full-pq-120|flash-full-ab-budget|flash-full-ab-reflect|flash-full-ab-no-alarm-text|flash-full-180|flash-code-180|mem-base|mem-notes|mem-search|mem-check|mem-cite|mem-ledger|mem-all|mem-complete|mem-autofill|mem3-base|mem3-complete|mem3-pro-base|mem3-pro-complete|flash-code-preempt-180|flash-code-preempt-schema-180}"
# the salt of the qwen3:8b runs: only the same salt gives the same eval seeds, so a different one stops the run
EXPECTED_SALT="bd19da6595bd653ec071cda68a4be0b7e529b4a1e4ad3d252671394c4179590e"

launch() {
  mkdir -p "$LOG_DIR"
  [ -s "$KEY_FILE" ] || { echo "missing $KEY_FILE"; exit 1; }
  [ -s "$PRICES" ] || { echo "missing $PRICES"; exit 1; }
  if pgrep -f "mac_deepseek_run.sh --pipeline" >/dev/null 2>&1; then
    echo "stopping the previous DeepSeek pipeline to restart it on the latest code (finished runs are kept)"
    pkill -f "mac_deepseek_run.sh --pipeline"; pkill -f "\.venv/bin/hb run --policy llm --base-url $BASE_URL"; sleep 2
  fi
  if [ -d "$DIR/.git" ]; then
    git -C "$DIR" fetch -q origin "$BRANCH" || { echo "git fetch failed in $DIR"; exit 1; }
    git -C "$DIR" checkout -q "$BRANCH" || { echo "could not switch $DIR to $BRANCH (uncommitted changes?)"; exit 1; }
    git -C "$DIR" pull --rebase -q origin "$BRANCH" || { echo "git pull failed in $DIR"; exit 1; }
  else
    git clone -q -b "$BRANCH" "$REPO_URL" "$DIR" || { echo "git clone failed"; exit 1; }
  fi
  nohup caffeinate -ims /bin/bash "$DIR/scripts/mac_deepseek_run.sh" --pipeline >>"$LOG" 2>&1 &
  echo $! >"$LOG_DIR/deepseek.pid"
  echo "started in the background (pid $!)."
  echo "log:      $LOG"
  echo "progress: https://github.com/langju123456/horizon-bench/blob/$BRANCH/$OUT/STATUS.md"
}

# ---------------------------------------------------------------------------------------------
log() { echo "[$(date '+%m-%d %H:%M:%S')] $*"; }

HB=".venv/bin/hb"
PY=".venv/bin/python"

spent() { "$HB" spend --prefix "$PREFIX" --raw 2>/dev/null || echo "?"; }

done_runs() {  # finished runs in one batch
  "$PY" - "$1" <<'EOF'
import sqlite3, sys
db = sqlite3.connect("runs/hb.sqlite", timeout=60)
print(db.execute("SELECT COUNT(*) FROM runs WHERE batch = ? AND status = 'done'", (sys.argv[1],)).fetchone()[0])
EOF
}

status_file() {
  local state="$1" detail="$2" b n
  mkdir -p "$DIR/$OUT"
  {
    echo "# DeepSeek cells: run status"
    echo
    echo "- state: **$state**"
    echo "- updated: $(date '+%Y-%m-%d %H:%M %Z')"
    echo "- code: $(git -C "$DIR" rev-parse --short HEAD 2>/dev/null) on $BRANCH"
    echo "- spent so far over ds-* batches: \$$(spent) of \$$CAP (peak prices, an upper bound)"
    echo "- eval salt sha256: ${SALT_HASH:-?}"
    echo "- plan: [PLAN.md](PLAN.md)"
    echo
    echo "| batch | finished runs |"
    echo "|---|---|"
    for b in $ALL_CELLS; do
      n="$(done_runs "ds-$b")"
      echo "| ds-$b | $n |"
    done
    echo
    echo "$detail"
    echo
    echo '## Last 40 log lines'
    echo
    echo '```'
    tail -n 40 "$LOG" 2>/dev/null
    echo '```'
  } >"$DIR/$OUT/STATUS.md"
}

publish() {
  local msg="$1"
  cd "$DIR" || return 1
  git add "$OUT" reports/t1-cache reports/t4-subagent reports/t5-multi-agent reports/t10-harness-vs-model reports/t11-profiles >/dev/null 2>&1
  if git diff --cached --quiet; then return 0; fi
  git -c user.name="Lang Ju" -c user.email="langju123456@gmail.com" commit -q -m "$msg"
  git pull --rebase -q origin "$BRANCH" || log "WARN: git pull --rebase failed"
  if git push -q origin "HEAD:$BRANCH"; then log "pushed: $msg"; else log "WARN: push failed (results stay in $DIR/$OUT)"; fi
}

fail() {
  log "FAILED: $1"
  status_file "failed" "Stopped at: $1"
  publish "DeepSeek cells: failed at $1"
  osascript -e "display notification \"stopped: $1\" with title \"horizon-bench DeepSeek\"" >/dev/null 2>&1
  rm -f "$LOG_DIR/deepseek.pid"
  exit 1
}

cell_args() {  # hb run arguments of one cell, after the common ones
  local flash="--model deepseek-flash --thinking disabled"
  case "$1" in
    flash-h60)     echo "$flash --horizon 60 --split eval --seeds $SEEDS_LEVER" ;;
    flash-guard)   echo "$flash --horizon 60 --split eval --seeds $SEEDS_MAIN --variant guard" ;;
    flash-tool)    echo "$flash --horizon 60 --split eval --seeds $SEEDS_MAIN --variant tool_hint" ;;
    flash-ctx)     echo "$flash --horizon 60 --split eval --seeds $SEEDS_SIDE --variant ctx_rule" ;;
    flash-h120)    echo "$flash --horizon 120 --split eval --seeds 20" ;;  # 10 in PLAN.md, 20 since T4
    flash-keep24)  echo "$flash --horizon 120 --split eval --seeds $SEEDS_SIDE --context-budget 4000 --keep-last-messages 24" ;;
    flash-keep8)   echo "$flash --horizon 120 --split eval --seeds $SEEDS_SIDE --context-budget 4000 --keep-last-messages 8" ;;
    flash-think)   echo "--model deepseek-flash --thinking enabled --max-tokens-per-call 8192 --horizon 60 --split eval --seeds $SEEDS_SIDE" ;;
    pro-h60)       echo "--model deepseek-v4-pro --thinking disabled --horizon 60 --split eval --seeds $SEEDS_SIDE" ;;
    flash-handoff) echo "$flash --family annual_handoff --variant handoff_full --horizon 12 --tool-observation unicode --split dev --seeds 2" ;;
    # PLAN-2.md: planning, the deadline notice, one call per reply, compaction modes
    flash-todo)          echo "$flash --horizon 60 --split eval --seeds $SEEDS_LEVER --variant todo" ;;
    flash-todo-noremind) echo "$flash --horizon 60 --split eval --seeds $SEEDS_LEVER --variant todo_noremind" ;;
    flash-deadline)      echo "$flash --horizon 60 --split eval --seeds $SEEDS_LEVER --variant deadline" ;;
    flash-one)           echo "$flash --horizon 60 --split eval --seeds $SEEDS_LEVER --calls-per-reply 1" ;;
    flash-one-deadline)  echo "$flash --horizon 60 --split eval --seeds $SEEDS_LEVER --calls-per-reply 1 --variant deadline" ;;
    flash-micro)     echo "$flash --horizon 120 --split eval --seeds $SEEDS_SIDE --context-budget 4000 --keep-last-messages 24 --compaction micro" ;;
    flash-summary)   echo "$flash --horizon 120 --split eval --seeds $SEEDS_SIDE --context-budget 4000 --keep-last-messages 24 --compaction summary" ;;
    flash-nocompact) echo "$flash --horizon 120 --split eval --seeds $SEEDS_SIDE --context-budget 1000000" ;;
    # T1 (docs/specs T1): one request change each, against flash-nocompact; flash-keep24 is the trim-tight arm
    flash-ts-prefix)    echo "$flash --horizon 120 --split eval --seeds $SEEDS_SIDE --context-budget 1000000 --cache-probe ts-prefix" ;;
    flash-ts-suffix)    echo "$flash --horizon 120 --split eval --seeds $SEEDS_SIDE --context-budget 1000000 --cache-probe ts-suffix" ;;
    # T11 (reports/t11-profiles/PLAN.md): seed indices 60-89
    flash-full-90)      echo "$flash --horizon 60 --split eval --seeds 90 --seed-from 60 --variant tool_hint,deadline" ;;
    flash-full-pf)      echo "$flash --horizon 60 --split eval --seeds 90 --seed-from 60 --variant tool_hint,deadline --profile deepseek:deepseek-flash" ;;
    flash-full-pq)      echo "$flash --horizon 60 --split eval --seeds 90 --seed-from 60 --variant tool_hint,deadline --profile ollama:hb-qwen3-8b" ;;
    # T11 round 2 (reports/t11-profiles/PLAN-2.md): Flash profile v2 on unseen seeds 90-119
    flash-full-120)     echo "$flash --horizon 60 --split eval --seeds 120 --seed-from 90 --variant tool_hint,deadline" ;;
    flash-full-pf2)     echo "$flash --horizon 60 --split eval --seeds 120 --seed-from 90 --variant tool_hint,deadline --profile deepseek:deepseek-flash" ;;
    flash-full-pq-120)  echo "$flash --horizon 60 --split eval --seeds 120 --seed-from 90 --variant tool_hint,deadline --profile ollama:hb-qwen3-8b" ;;
    # T11 round 3 (reports/t11-profiles/PLAN-3.md): qwen3:8b's profile taken apart, same seeds 90-119
    flash-full-ab-*)    echo "$flash --horizon 60 --split eval --seeds 120 --seed-from 90 --variant tool_hint,deadline --profile ablation:${1#flash-full-ab-} --profile-dir reports/t11-profiles/ablation" ;;
    # T16 (reports/t16-code-actions/PLAN.md): JSON against code actions, eval seeds 150-179
    flash-full-180)     echo "$flash --horizon 60 --split eval --seeds 180 --seed-from 150 --variant tool_hint,deadline" ;;
    flash-code-180)     echo "$flash --horizon 60 --split eval --seeds 180 --seed-from 150 --variant tool_hint,deadline --action-mode code" ;;
    # T16 round two (reports/t16-code-actions/PLAN-2.md): code actions with preemption, same seeds
    flash-code-preempt-180) echo "$flash --horizon 60 --split eval --seeds 180 --seed-from 150 --variant tool_hint,deadline --action-mode code --code-preempt" ;;
    flash-code-preempt-schema-180) echo "$flash --horizon 60 --split eval --seeds 180 --seed-from 150 --variant tool_hint,deadline --action-mode code --code-preempt --code-schema" ;;
    # T17 (reports/t17-report-memory/PLAN.md): report memory, eval seeds 180-209
    mem-*)              local m="${1#mem-}" v="tool_hint,deadline"
                        case "$m" in base) ;; all) v="$v,mem_notes,mem_search,mem_check,mem_cite" ;; *) v="$v,mem_$m" ;; esac
                        echo "$flash --horizon 60 --split eval --seeds 210 --seed-from 180 --variant $v --profile ablation:budget --profile-dir reports/t11-profiles/ablation" ;;
    # T17 round three (reports/t17-report-memory/PLAN-3.md): fresh seeds 210-239, Flash and Pro
    mem3-*)             local m="${1#mem3-}" model="$flash" v="tool_hint,deadline"
                        case "$m" in pro-*) model="--model deepseek-v4-pro --thinking disabled"; m="${m#pro-}" ;; esac
                        [ "$m" = complete ] && v="$v,mem_complete"
                        echo "$model --horizon 60 --split eval --seeds 240 --seed-from 210 --variant $v --profile ablation:budget --profile-dir reports/t11-profiles/ablation" ;;
    # T10 (reports/t10-harness-vs-model/PLAN.md)
    flash-full)         echo "$flash --horizon 60 --split eval --seeds 30 --variant tool_hint,deadline" ;;
    flash-full-offload) echo "$flash --horizon 60 --split eval --seeds 30 --variant tool_hint,deadline,offload" ;;
    pro-full)           echo "--model deepseek-v4-pro --thinking disabled --horizon 60 --split eval --seeds 10 --variant tool_hint,deadline" ;;
    pro-full-offload)   echo "--model deepseek-v4-pro --thinking disabled --horizon 60 --split eval --seeds 10 --variant tool_hint,deadline,offload" ;;
    # T5 (reports/t5-multi-agent/PLAN.md)
    flash-split)        echo "$flash --horizon 60 --split eval --seeds 30 --variant split" ;;
    flash-split-k8)     echo "$flash --horizon 60 --split eval --seeds 30 --variant split_k8" ;;
    # T4 (reports/t4-subagent/PLAN.md)
    flash-delegate)     echo "$flash --horizon 120 --split eval --seeds 20 --variant delegate" ;;
    flash-autohandoff)  echo "$flash --horizon 120 --split eval --seeds 20 --variant auto_handoff" ;;
    flash-tool-shuffle) echo "$flash --horizon 120 --split eval --seeds $SEEDS_SIDE --context-budget 1000000 --cache-probe tool-shuffle" ;;
    # T19 quant S2 (reports/t19-quant/PLAN.md): factor mining on the synthetic market, eval seed indices 0-29
    quant-*)            local m="${1#quant-}" v="" act=""
                        case "$m" in base) ;; code) act="--action-mode code" ;; ledger) v="ledger_cite" ;;
                          budget) v="trial_budget" ;; pit) v="pit_guard" ;; all) v="ledger_cite,trial_budget,pit_guard" ;;
                          *) return 1 ;; esac
                        echo "$flash --family quant_factor --horizon 40 --split eval --seeds 30 ${v:+--variant $v} $act" ;;
    *) return 1 ;;
  esac
}

hb_llm() {  # hb run with the common DeepSeek arguments; the key is read from the file, never passed as text
  local name="$1" extra="$2"
  # shellcheck disable=SC2086  # $extra is a list of options on purpose
  "$HB" run --policy llm --base-url "$BASE_URL" --api-key-file "$KEY_FILE" --prices "$PRICES" --tools rich \
        --name "$name" --budget-usd "$CAP" --budget-prefix "$PREFIX" $extra
}

run_lane() {
  local item cell part args rc
  for item in "$@"; do
    cell="${item%%@*}"
    args="$(cell_args "$cell")" || { log "unknown cell $cell"; continue; }
    if [ "$item" != "$cell" ]; then  # cell@LO-HI: the later --seeds wins in argparse
      part="${item#*@}"
      args="$args --seeds ${part#*-} --seed-from ${part%-*}"
    fi
    log "cell ds-$item starts: $args"
    hb_llm "ds-$cell" "$args"
    rc=$?
    if [ "$rc" -eq 3 ]; then log "cell ds-$item: budget cap reached, lane stops"; return 0; fi
    [ "$rc" -eq 0 ] || log "WARN: cell ds-$item exited $rc (finished runs are kept; rerun to continue)"
    log "cell ds-$item finished"
  done
}

compare_if() {  # hb compare base against the arms that have finished runs; skip when base has none
  # CMP_SEEDS=LO:HI before the call keeps those seed indices only
  local out="$1" base="$2" arm arms="" range=""
  shift 2
  [ "$(done_runs "$base")" -gt 0 ] 2>/dev/null || return 0
  for arm in "$@"; do
    if [ "$(done_runs "$arm")" -gt 0 ] 2>/dev/null; then arms="$arms --arm $arm"; fi
  done
  [ -n "$arms" ] || return 0
  [ -n "${CMP_SEEDS:-}" ] && range="--seeds $CMP_SEEDS"
  # shellcheck disable=SC2086
  "$HB" compare --base "$base" $arms $range --resamples 5000 --out "$OUT/$out" >/dev/null \
    || log "WARN: compare $out failed"
}

summarize() {
  local b batches=""
  cd "$DIR" || return 1
  compare_if model-qwen-h60.md retest-base ds-flash-h60 ds-pro-h60 ds-flash-think
  compare_if model-qwen-h120.md qwen3-8b-nothink ds-flash-h120
  compare_if flash-h60-arms.md ds-flash-h60 ds-flash-guard ds-flash-tool ds-flash-ctx ds-flash-think ds-pro-h60
  compare_if context-trim.md ds-flash-h120 ds-flash-keep24 ds-flash-keep8
  local half range
  for half in design:0:30 heldout:30:60; do
    range="${half#*:}"
    half="${half%%:*}"
    CMP_SEEDS="$range" compare_if "planning-$half.md" ds-flash-h60 ds-flash-todo ds-flash-todo-noremind ds-flash-deadline
    CMP_SEEDS="$range" compare_if "planning-reminder-$half.md" ds-flash-todo-noremind ds-flash-todo
    CMP_SEEDS="$range" compare_if "calls-per-reply-$half.md" ds-flash-h60 ds-flash-one ds-flash-one-deadline
    CMP_SEEDS="$range" compare_if "calls-per-reply-deadline-$half.md" ds-flash-deadline ds-flash-one-deadline
  done
  compare_if compaction.md ds-flash-keep24 ds-flash-micro ds-flash-summary ds-flash-nocompact
  "$PY" scripts/deepseek_summary.py --out "$OUT/summary.md" >/dev/null || log "WARN: summary table failed"
  OUT="reports/t1-cache" compare_if compare.md ds-flash-nocompact ds-flash-ts-prefix ds-flash-ts-suffix \
    ds-flash-tool-shuffle ds-flash-keep24
  OUT="reports/t4-subagent" compare_if compare.md ds-flash-h120 ds-flash-delegate ds-flash-autohandoff
  CMP_SEEDS="0:30" OUT="reports/t5-multi-agent" compare_if compare.md ds-flash-h60 ds-flash-split ds-flash-split-k8
  CMP_SEEDS="0:30" OUT="reports/t10-harness-vs-model" compare_if flash.md ds-flash-h60 ds-flash-full ds-flash-full-offload
  CMP_SEEDS="0:30" OUT="reports/t10-harness-vs-model" compare_if flash-offload-vs-full.md ds-flash-full ds-flash-full-offload
  OUT="reports/t10-harness-vs-model" compare_if pro.md ds-pro-h60 ds-pro-full ds-pro-full-offload
  CMP_SEEDS="60:90" OUT="reports/t11-profiles" compare_if flash-profiles.md ds-flash-full-90 ds-flash-full-pf ds-flash-full-pq
  CMP_SEEDS="90:120" OUT="reports/t11-profiles" compare_if flash-profiles-2.md ds-flash-full-120 ds-flash-full-pf2 ds-flash-full-pq-120
  CMP_SEEDS="180:210" OUT="reports/t17-report-memory" compare_if memory.md ds-mem-base ds-mem-notes ds-mem-search ds-mem-check ds-mem-cite ds-mem-ledger ds-mem-all
  CMP_SEEDS="180:210" OUT="reports/t17-report-memory" compare_if memory-2-vs-ledger.md ds-mem-ledger ds-mem-complete ds-mem-autofill
  CMP_SEEDS="180:210" OUT="reports/t17-report-memory" compare_if memory-2-vs-base.md ds-mem-base ds-mem-complete ds-mem-autofill
  CMP_SEEDS="210:240" OUT="reports/t17-report-memory" compare_if memory-3-flash.md ds-mem3-base ds-mem3-complete
  CMP_SEEDS="210:240" OUT="reports/t17-report-memory" compare_if memory-3-pro.md ds-mem3-pro-base ds-mem3-pro-complete
  CMP_SEEDS="150:180" OUT="reports/t16-code-actions" compare_if json-vs-code.md ds-flash-full-180 ds-flash-code-180
  CMP_SEEDS="150:180" OUT="reports/t16-code-actions" compare_if preempt-vs-code.md ds-flash-code-180 ds-flash-code-preempt-180
  CMP_SEEDS="150:180" OUT="reports/t16-code-actions" compare_if preempt-vs-json.md ds-flash-full-180 ds-flash-code-preempt-180
  CMP_SEEDS="150:180" OUT="reports/t16-code-actions" compare_if schema-vs-preempt.md ds-flash-code-preempt-180 ds-flash-code-preempt-schema-180
  CMP_SEEDS="150:180" OUT="reports/t16-code-actions" compare_if schema-vs-json.md ds-flash-full-180 ds-flash-code-preempt-schema-180
  CMP_SEEDS="90:120" OUT="reports/t11-profiles" compare_if ablation-vs-none.md ds-flash-full-120 ds-flash-full-ab-budget ds-flash-full-ab-reflect ds-flash-full-ab-no-alarm-text
  CMP_SEEDS="90:120" OUT="reports/t11-profiles" compare_if ablation-vs-whole.md ds-flash-full-pq-120 ds-flash-full-ab-budget ds-flash-full-ab-reflect ds-flash-full-ab-no-alarm-text
  OUT="reports/t10-harness-vs-model" compare_if pro-vs-flash-plain.md ds-flash-h60 ds-pro-h60
  OUT="reports/t10-harness-vs-model" compare_if pro-vs-flash-full.md ds-flash-full ds-pro-full
  OUT="reports/t10-harness-vs-model" compare_if pro-vs-flash-offload.md ds-flash-full-offload ds-pro-full-offload
  OUT="reports/t10-harness-vs-model" compare_if flash-full-vs-pro-plain.md ds-pro-h60 ds-flash-full ds-flash-full-offload
  OUT="reports/t19-quant" compare_if quant-arms.md ds-quant-base ds-quant-ledger ds-quant-budget ds-quant-pit ds-quant-all ds-quant-code
  if [ "$(done_runs ds-flash-full)" -gt 0 ] 2>/dev/null; then
    "$PY" scripts/t10_report.py --out reports/t10-harness-vs-model >/dev/null || log "WARN: t10 report failed"
  fi
  if [ "$(done_runs ds-flash-ts-prefix)" -gt 0 ] 2>/dev/null; then
    "$PY" scripts/t1_cache_report.py --out reports/t1-cache --prices "$PRICES" >/dev/null || log "WARN: t1 report failed"
  fi
  for b in retest-base qwen3-8b-nothink ds-flash-h60 ds-flash-guard ds-flash-tool ds-flash-ctx ds-flash-h120 \
           ds-flash-keep24 ds-flash-keep8 ds-flash-think ds-pro-h60 ds-flash-todo ds-flash-todo-noremind \
           ds-flash-deadline ds-flash-one ds-flash-one-deadline ds-flash-micro ds-flash-summary ds-flash-nocompact; do
    if [ "$(done_runs "$b")" -gt 0 ] 2>/dev/null; then batches="$batches --batch $b"; fi
  done
  # shellcheck disable=SC2086
  [ -n "$batches" ] && { "$HB" report --name deepseek $batches >/dev/null || log "WARN: report failed"; }
  if [ "$(done_runs ds-flash-handoff)" -gt 0 ] 2>/dev/null; then
    "$HB" report --name handoff --batch ds-flash-handoff --reports-dir "$OUT" >/dev/null \
      || log "WARN: handoff report failed"
  fi
  return 0
}

smoke() {  # three short PUBLIC dev runs: one per model and thinking setting, before any eval seed is spent
  local sm="$1" out rid
  out="$(hb_llm "$sm-flash" "--model deepseek-flash --thinking disabled --horizon 10 --split dev --seeds 1" 2>&1)" \
    || fail "smoke flash: $(echo "$out" | tail -3)"
  echo "$out"
  case "$out" in *abort:llm_errors*) fail "smoke flash: the model calls failed (see log)" ;; esac
  out="$(hb_llm "$sm-think" "--model deepseek-flash --thinking enabled --max-tokens-per-call 8192 --horizon 10 --split dev --seeds 1" 2>&1)" \
    || fail "smoke thinking: $(echo "$out" | tail -3)"
  echo "$out"
  case "$out" in *abort:llm_errors*) fail "smoke thinking: the model calls failed (see log)" ;; esac
  out="$(hb_llm "$sm-pro" "--model deepseek-v4-pro --thinking disabled --horizon 6 --split dev --seeds 1" 2>&1)" \
    || fail "smoke pro: $(echo "$out" | tail -3)"
  echo "$out"
  case "$out" in *abort:llm_errors*) fail "smoke pro: the model calls failed (see log)" ;; esac
  # The switch must be in every request, and no reasoning may come back where it is off. Where it is on, the model
  # decides how long to think and may spend 0 tokens on a call (seen on this prompt), so that is logged, not failed.
  "$PY" - "$sm" <<'EOF' || fail "smoke: the thinking switch did not take effect (see log)"
import json, sqlite3, sys
db = sqlite3.connect("runs/hb.sqlite", timeout=60)
sm, ok = sys.argv[1], True
for kind, want in (("flash", "disabled"), ("think", "enabled"), ("pro", "disabled")):
    batch = f"{sm}-{kind}"
    events = [json.loads(e[0]) for e in db.execute(
        "SELECT e.event FROM session_events e JOIN runs r ON r.run_id = e.run_id WHERE r.batch = ?", (batch,))]
    sent = [e["params"].get("thinking", {}).get("type") for e in events if e["kind"] == "request"]
    recs = [json.loads(r[0]) for r in db.execute(
        "SELECT s.record FROM steps s JOIN runs r ON r.run_id = s.run_id WHERE r.batch = ?", (batch,))]
    spent = [r.get("reasoning_tokens") for r in recs if r.get("llm_call")]
    print(f"{kind}: thinking sent {sent}, reasoning tokens per call {spent}")
    ok &= bool(sent) and all(t == want for t in sent)
    if want == "disabled":
        ok &= all(not t for t in spent) and not any(r.get("reasoning_chars") for r in recs)
sys.exit(0 if ok else 1)
EOF
  for rid in "$sm-flash-llm-rich-h10-dev000" "$sm-think-llm-rich-h10-dev000" "$sm-pro-llm-rich-h6-dev000"; do
    "$HB" request "$rid" | tail -1 || fail "smoke: requests of $rid do not rebuild from the session events"
  done
}

pipeline() {
  SALT_HASH=""
  ALL_CELLS="$(echo "$LANES_SPEC" | tr -s '| ' '\n' | sed 's/@.*//' | awk 'NF && !seen[$0]++' | tr '\n' ' ')"
  cd "$DIR" || fail "repo directory missing"
  log "==== DeepSeek cells start ($(git rev-parse --short HEAD) on $(git rev-parse --abbrev-ref HEAD)), cap \$$CAP ===="
  [ -f "$OUT/PLAN.md" ] || fail "$OUT/PLAN.md is missing: the plan must be committed before any run"
  [ -x "$HB" ] || fail "no .venv in $DIR (set it up with: python3 -m venv .venv && .venv/bin/pip install -e .)"
  "$PY" -m pip install -q -e . >/dev/null 2>&1 || fail "pip install"
  "$HB" spend --help >/dev/null 2>&1 || fail "this checkout has no hb spend (wrong branch?)"
  SALT_HASH="$("$PY" -c 'from horizon_bench.spec import load_salt, salt_hash; print(salt_hash(load_salt(create=False)))' 2>/dev/null)"
  [ "$SALT_HASH" = "$EXPECTED_SALT" ] || fail "eval salt differs from the qwen3:8b runs (got ${SALT_HASH:0:12}): the seeds would not be the same"
  "$PY" - "$KEY_FILE" "$BASE_URL" <<'EOF' || fail "DeepSeek /models check failed (key or network)"
import sys, urllib.request
key = open(sys.argv[1]).read().strip()
req = urllib.request.Request(sys.argv[2] + "/models", headers={"Authorization": "Bearer " + key})
with urllib.request.urlopen(req, timeout=30) as r:
    print("DeepSeek /models: HTTP", r.status)
EOF
  log "spent before this start: \$$(spent)"
  status_file "running" "Phase: smoke runs"
  publish "DeepSeek cells: plan and status"

  smoke "ds-smoke-$(git rev-parse --short HEAD)"
  log "smoke runs passed; spent \$$(spent)"

  local lane lanes pids="" pid alive tick=0 IFS_OLD="$IFS"
  IFS='|'
  # shellcheck disable=SC2206
  lanes=($LANES_SPEC)
  IFS="$IFS_OLD"
  for lane in "${lanes[@]}"; do
    # shellcheck disable=SC2086
    run_lane $lane &
    pids="$pids $!"
    log "lane started (pid $!): $lane"
    sleep 5
  done
  status_file "running" "Lanes: $LANES_SPEC"
  publish "DeepSeek cells: lanes started"

  while :; do
    alive=0
    for pid in $pids; do kill -0 "$pid" 2>/dev/null && alive=1; done
    [ "$alive" -eq 1 ] || break
    sleep 60
    tick=$((tick + 1))
    if [ $((tick % 10)) -eq 0 ]; then
      summarize
      status_file "running" "Lanes: $LANES_SPEC"
      publish "DeepSeek cells: progress (\$$(spent) spent)"
    fi
  done
  wait

  summarize
  status_file "done" "All lanes finished. Comparisons: model-qwen-h60.md, model-qwen-h120.md, flash-h60-arms.md, context-trim.md; report: report.md"
  publish "DeepSeek cells: done (\$$(spent) spent)"
  osascript -e 'display notification "DeepSeek cells finished and pushed" with title "horizon-bench DeepSeek"' >/dev/null 2>&1
  log "==== done ===="
  rm -f "$LOG_DIR/deepseek.pid"
}

if [ "${1:-}" = "--pipeline" ]; then
  pipeline
else
  launch
fi
