#!/bin/bash
# DeepSeek cells of the follow-up experiments (each group has a PLAN under reports/), on the Mac that holds the
# eval salt and the run store. One command per group, unattended:
#
#   bash ~/code/horizon-bench/scripts/mac_a_line.sh quant2
#
# Same key, prices and store as scripts/mac_deepseek_run.sh, but its own batch prefix (dsa-) and its own cap over
# every dsa-* batch (HB_A_CAP_USD, default 10). Cells run in parallel lanes; when the lanes are done the group's
# comparisons are written, committed as Lang Ju and pushed to main. Running a group again continues: finished runs
# are skipped and an interrupted run resumes from its checkpoint. Written for the stock macOS bash 3.2.

set -uo pipefail

DIR="${HB_DIR:-$HOME/code/horizon-bench}"
LOG_DIR="$HOME/.horizon-bench"
KEY_FILE="$LOG_DIR/deepseek.key"
PRICES="$LOG_DIR/deepseek-prices.json"
BASE_URL="https://api.deepseek.com"
PREFIX="dsa-"
CAP="${HB_A_CAP_USD:-10}"
HB=".venv/bin/hb"
PY=".venv/bin/python"

log() { echo "[$(date '+%m-%d %H:%M:%S')] $*"; }

FLASH="--model deepseek-flash --thinking disabled"
CODE="--action-mode code --code-preempt --code-schema"

cell_args() {  # hb run arguments of one cell, after the common ones
  case "$1" in
    # T19 PLAN-2 (reports/t19-quant/PLAN-2.md): does the agent catch look-ahead itself? eval seed indices 0-29
    quant-base)        echo "$FLASH --family quant_factor --horizon 40 --split eval --seeds 30" ;;
    quant-dates)       echo "$FLASH --family quant_factor --horizon 40 --split eval --seeds 30 --variant field_dates" ;;
    quant-check)       echo "$FLASH --family quant_factor --horizon 40 --split eval --seeds 30 --variant pit_check" ;;
    quant-critic)      echo "$FLASH --family quant_factor --horizon 40 --split eval --seeds 30 --variant self_check" ;;
    quant-critic-list) echo "$FLASH --family quant_factor --horizon 40 --split eval --seeds 30 --variant self_check_list" ;;
    # T19 PLAN-3 (reports/t19-quant/PLAN-3.md)
    quant-pin)         echo "$FLASH --family quant_factor --horizon 40 --split eval --seeds 30 --variant pin_dictionary" ;;
    quant-pin-list)    echo "$FLASH --family quant_factor --horizon 40 --split eval --seeds 30 --variant pin_dictionary,self_check_list" ;;
    # T16 round four (reports/t16-code-actions/PLAN-4.md): calls per program, eval seed indices 150-179
    json)     echo "$FLASH --horizon 60 --split eval --seeds 180 --seed-from 150 --variant tool_hint,deadline" ;;
    code-k10) echo "$FLASH --horizon 60 --split eval --seeds 180 --seed-from 150 --variant tool_hint,deadline $CODE" ;;
    code-k3)  echo "$FLASH --horizon 60 --split eval --seeds 180 --seed-from 150 --variant tool_hint,deadline $CODE --code-max-calls 3" ;;
    code-k1)  echo "$FLASH --horizon 60 --split eval --seeds 180 --seed-from 150 --variant tool_hint,deadline $CODE --code-max-calls 1" ;;
    # swarm round two (reports/swarm/PLAN-2.md), eval seed indices 0-29
    rental-code) echo "$FLASH --family rental --horizon 60 --split eval --seeds 30 --variant rules_code,rental_v2" ;;
    rental-r3)   echo "$FLASH --family rental --horizon 60 --split eval --seeds 30 --variant rules_code,rental_v2,spec_viewing,close_check,urgent_notice" ;;
    swarm)       echo "SWARM ds-rental-v2-code" ;;
    swarm-r3)    echo "SWARM ds-rental-v2-round3" ;;
    # swarm round three (reports/swarm/PLAN-3.md)
    swarm-lessons) echo "SWARM ds-rental-v2-round3 --lessons" ;;
    # T19 PLAN-4 (reports/t19-quant/PLAN-4.md)
    quant-pin-list-force) echo "$FLASH --family quant_factor --horizon 40 --split eval --seeds 30 --variant pin_dictionary,self_check_list,deadline,force_finish" ;;
    # T17 round five (reports/t17-report-memory/PLAN-5.md)
    mem-flash-force) echo "$FLASH --horizon 60 --split eval --seeds 240 --seed-from 210 --variant tool_hint,deadline,mem_complete,force_finish --profile ablation:budget --profile-dir reports/t11-profiles/ablation" ;;
    mem-pro-force)   echo "--model deepseek-v4-pro --thinking disabled --horizon 60 --split eval --seeds 240 --seed-from 210 --variant tool_hint,deadline,mem_complete,force_finish --calls-per-reply 1 --profile ablation:budget --profile-dir reports/t11-profiles/ablation" ;;
    mem-autofill-force) echo "$FLASH --horizon 60 --split eval --seeds 210 --seed-from 180 --variant tool_hint,deadline,mem_autofill,force_finish --profile ablation:budget --profile-dir reports/t11-profiles/ablation" ;;
    mem-all-force)   echo "$FLASH --horizon 60 --split eval --seeds 210 --seed-from 180 --variant tool_hint,deadline,mem_notes,mem_search,mem_check,mem_cite,force_finish --profile ablation:budget --profile-dir reports/t11-profiles/ablation" ;;
    *) return 1 ;;
  esac
}

lanes() {  # the lanes of a group: cells separated by spaces, lanes by "|"
  case "$1" in
    quant2) echo "quant-base quant-critic|quant-dates quant-critic-list|quant-check" ;;
    code4)  echo "json code-k1|code-k10|code-k3" ;;
    quant3) echo "quant-pin|quant-pin-list" ;;
    swarm2) echo "rental-code|rental-r3|swarm|swarm-r3" ;;
    mem5)   echo "mem-flash-force mem-pro-force|mem-all-force" ;;
    next1)  echo "swarm-lessons|quant-pin-list-force" ;;
    next2)  echo "mem-autofill-force" ;;
    *) return 1 ;;
  esac
}

summarize() {  # comparisons of a group, written under reports/
  case "$1" in
    quant2)
      "$HB" compare --base dsa-quant-base --arm dsa-quant-dates --arm dsa-quant-check --arm dsa-quant-critic \
        --arm dsa-quant-critic-list --resamples 10000 --out reports/t19-quant/plan2-arms.md >/dev/null \
        || log "WARN: compare failed"
      "$HB" compare --base ds-quant-base --arm dsa-quant-base --resamples 10000 \
        --out reports/t19-quant/plan2-base-repeat.md >/dev/null || log "WARN: base repeat compare failed"
      "$PY" scripts/t19_rescore.py --out reports/t19-quant/rescore.md >/dev/null || log "WARN: rescore failed"
      "$PY" scripts/t19_rescore.py --batch dsa-quant-base --batch dsa-quant-dates --batch dsa-quant-check \
        --batch dsa-quant-critic --batch dsa-quant-critic-list --out reports/t19-quant/plan2-behaviour.md \
        --json reports/t19-quant/plan2-runs.json >/dev/null || log "WARN: plan2 behaviour failed"
      echo "reports/t19-quant" ;;
    quant3)
      "$HB" compare --base dsa-quant-critic-list --arm dsa-quant-pin-list --resamples 10000 \
        --out reports/t19-quant/plan3-reviewer.md >/dev/null || log "WARN: compare failed"
      "$HB" compare --base dsa-quant-base --arm dsa-quant-pin --arm dsa-quant-pin-list --resamples 10000 \
        --out reports/t19-quant/plan3-vs-base.md >/dev/null || log "WARN: compare failed"
      "$PY" scripts/t19_rescore.py --batch dsa-quant-base --batch dsa-quant-pin --batch dsa-quant-critic-list \
        --batch dsa-quant-pin-list --out reports/t19-quant/plan3-behaviour.md >/dev/null || log "WARN: behaviour failed"
      echo "reports/t19-quant" ;;
    code4)
      local o="reports/t16-code-actions"
      "$HB" compare --base dsa-code-k10 --arm dsa-code-k3 --arm dsa-code-k1 --resamples 10000 \
        --out "$o/k-vs-k10.md" >/dev/null || log "WARN: compare failed"
      "$HB" compare --base dsa-json --arm dsa-code-k10 --arm dsa-code-k3 --arm dsa-code-k1 --resamples 10000 \
        --out "$o/k-vs-json.md" >/dev/null || log "WARN: compare failed"
      "$HB" compare --base ds-flash-full-180 --arm dsa-json --seeds 150:180 --resamples 10000 \
        --out "$o/json-repeat.md" >/dev/null || log "WARN: compare failed"
      "$HB" compare --base ds-flash-code-preempt-schema-180 --arm dsa-code-k10 --seeds 150:180 --resamples 10000 \
        --out "$o/k10-repeat.md" >/dev/null || log "WARN: compare failed"
      echo "$o" ;;
    swarm2)
      "$PY" scripts/swarm2_results.py --out reports/swarm/results-2.md >/dev/null || log "WARN: swarm2 results failed"
      echo "reports/swarm" ;;
    next1)
      "$PY" scripts/swarm3_results.py --out reports/swarm/results-3.md >/dev/null || log "WARN: swarm3 results failed"
      "$HB" compare --base dsa-quant-pin-list --arm dsa-quant-pin-list-force --resamples 10000 \
        --out reports/t19-quant/plan4-force.md >/dev/null || log "WARN: compare failed"
      "$HB" compare --base dsa-quant-check --arm dsa-quant-pin-list-force --resamples 10000 \
        --out reports/t19-quant/plan4-vs-check.md >/dev/null || log "WARN: compare failed"
      "$PY" scripts/t19_rescore.py --batch dsa-quant-pin-list --batch dsa-quant-pin-list-force --batch dsa-quant-check \
        --out reports/t19-quant/plan4-behaviour.md >/dev/null || log "WARN: behaviour failed"
      echo "reports/swarm reports/t19-quant" ;;
    next2)
      "$HB" compare --base ds-mem-autofill --arm dsa-mem-autofill-force --seeds 180:210 --resamples 10000 \
        --out reports/t17-report-memory/autofill-force.md >/dev/null || log "WARN: compare failed"
      "$HB" compare --base ds-mem-base --arm dsa-mem-autofill-force --seeds 180:210 --resamples 10000 \
        --out reports/t17-report-memory/autofill-force-vs-base.md >/dev/null || log "WARN: compare failed"
      echo "reports/t17-report-memory" ;;
    mem5)
      local o="reports/t17-report-memory"
      "$HB" compare --base ds-mem3-complete --arm dsa-mem-flash-force --seeds 210:240 --resamples 10000 \
        --out "$o/force-flash.md" >/dev/null || log "WARN: compare failed"
      "$HB" compare --base ds-mem3-pro-complete-one --arm dsa-mem-pro-force --seeds 210:240 --resamples 10000 \
        --out "$o/force-pro.md" >/dev/null || log "WARN: compare failed"
      "$HB" compare --base ds-mem-all --arm dsa-mem-all-force --seeds 180:210 --resamples 10000 \
        --out "$o/force-all-vs-all.md" >/dev/null || log "WARN: compare failed"
      "$HB" compare --base ds-mem-base --arm dsa-mem-all-force --seeds 180:210 --resamples 10000 \
        --out "$o/force-all-vs-base.md" >/dev/null || log "WARN: compare failed"
      echo "$o" ;;
    *) return 1 ;;
  esac
}

hb_llm() {  # the key is read from the file, never passed as text
  local name="$1" extra="$2"
  # shellcheck disable=SC2086  # $extra is a list of options on purpose
  nice -n 10 "$HB" run --policy llm --base-url "$BASE_URL" --api-key-file "$KEY_FILE" --prices "$PRICES" \
        --tools rich --name "$name" --budget-usd "$CAP" --budget-prefix "$PREFIX" $extra
}

run_lane() {
  local cell args rc
  for cell in "$@"; do
    args="$(cell_args "$cell")" || { log "unknown cell $cell"; continue; }
    log "cell $PREFIX$cell starts: $args"
    case "$args" in
      SWARM\ *)  # a swarm cell: settings and seeds from a stored single-agent batch (scripts/swarm_run.py)
        read -r base extra <<<"${args#SWARM }"
        # shellcheck disable=SC2086  # $extra holds swarm_run options on purpose
        nice -n 10 "$PY" scripts/swarm_run.py --mode merge --name "$PREFIX$cell" --base "$base" $extra --seeds 30 \
          --api-key-file "$KEY_FILE" --budget-prefix "$PREFIX" --budget-usd "$CAP" --total-prefix "$PREFIX" \
          --total-cap "$CAP"
        rc=$? ;;
      *) hb_llm "$PREFIX$cell" "$args"; rc=$? ;;
    esac
    if [ "$rc" -eq 3 ]; then log "cell $PREFIX$cell: budget cap reached, lane stops"; return 0; fi
    [ "$rc" -eq 0 ] || log "WARN: cell $PREFIX$cell exited $rc (finished runs are kept; rerun to continue)"
    log "cell $PREFIX$cell finished"
  done
}

publish() {
  local group="$1" out="$2"
  # shellcheck disable=SC2086  # $out may list several report folders
  git add $out >/dev/null 2>&1
  if git diff --cached --quiet; then log "nothing new to commit"; return 0; fi
  git -c user.name="Lang Ju" -c user.email="langju123456@gmail.com" commit -q -m "Results: $group cells ($PREFIX*)"
  git pull --rebase -q origin main || log "WARN: git pull --rebase failed"
  if git push -q origin HEAD:main; then log "pushed: $group"; else log "WARN: push failed (results stay in $DIR/$out)"; fi
}

pipeline() {
  local group="$1" spec lane pids="" out
  cd "$DIR" || exit 1
  spec="$(lanes "$group")" || { log "unknown group $group"; exit 1; }
  log "==== $group starts (cap \$$CAP over $PREFIX*; spent so far \$$("$HB" spend --prefix "$PREFIX" --raw 2>/dev/null)) ===="
  local IFS_OLD="$IFS"
  IFS='|'
  for lane in $spec; do
    IFS="$IFS_OLD"
    # shellcheck disable=SC2086  # a lane is a list of cells on purpose
    run_lane $lane &
    pids="$pids $!"
    IFS='|'
  done
  IFS="$IFS_OLD"
  for p in $pids; do wait "$p"; done
  out="$(summarize "$group")"
  publish "$group" "$out"
  log "==== $group done (spent \$$("$HB" spend --prefix "$PREFIX" --raw 2>/dev/null) over $PREFIX*) ===="
}

if [ "${1:-}" = "--pipeline" ]; then
  pipeline "$2"
  exit 0
fi

group="${1:?usage: mac_a_line.sh <group>}"
mkdir -p "$LOG_DIR"
[ -s "$KEY_FILE" ] || { echo "missing $KEY_FILE"; exit 1; }
[ -s "$PRICES" ] || { echo "missing $PRICES"; exit 1; }
lanes "$group" >/dev/null || { echo "unknown group $group"; exit 1; }
git -C "$DIR" pull --rebase -q origin main || { echo "git pull failed in $DIR"; exit 1; }
"$DIR/.venv/bin/pip" install -q -e "$DIR" >/dev/null 2>&1 || true
nohup caffeinate -ims /bin/bash "$DIR/scripts/mac_a_line.sh" --pipeline "$group" >>"$LOG_DIR/a-line.log" 2>&1 &
echo "started $group in the background (pid $!); log: $LOG_DIR/a-line.log"
