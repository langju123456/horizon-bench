#!/usr/bin/env bash
# Local multi-model rental runs and the LoRA SFT loop on the Mac, no paid API (reports/sft-loop/README.md).
#
#   bash scripts/local_eval.sh chain        # everything below in order, meant for nohup
#   bash scripts/local_eval.sh mlxchain     # only the MLX part: fetch, export, lengths, smoke, train, base, sft
#   bash scripts/local_eval.sh export       # SFT data from expert shifts on dev seeds (scripts/export_sft.py)
#   bash scripts/local_eval.sh lengths      # token lengths of the examples with the MLX tokenizer
#   bash scripts/local_eval.sh smoke        # does mlx_lm.server return tool calls for this model?
#   bash scripts/local_eval.sh train        # LoRA on the train split, prompt masked (only the target turn learned)
#   bash scripts/local_eval.sh mlx-eval base|sft
#   bash scripts/local_eval.sh ollama qwen3:4b
#
# Eval runs: rental, rules_code,rental_v2, horizon 60, thinking off, eval seeds 0..HB_SEEDS-1 (default 10), the same
# settings as the paid DeepSeek arms. Base and tuned are both served by mlx_lm.server so the comparison is paired.
set -o pipefail  # no -u: macOS bash 3.2 treats an empty array as unbound
cd "$HOME/code/horizon-bench" || exit 1
export PATH=/opt/homebrew/bin:/usr/local/bin:$PATH
HB=.venv/bin/hb
PY=.venv/bin/python
MLX="$HOME/code/hb-sft-venv/bin/python"
OUT="${HB_SFT_DIR:-$HOME/.horizon-bench/sft}"
LOG="$HOME/.horizon-bench/sft-loop.log"
SEEDS="${HB_SEEDS:-10}"
MODELS="$HOME/models"
BASE="${HB_MLX_BASE:-$MODELS/Qwen3-1.7B-mlx-4bit}"  # local: Hugging Face answered 429 from this network
ITERS="${HB_ITERS:-400}"
PORT=8091
COMMON=(--family rental --policy llm --no-think --tools rich --horizon 60 --split eval --seeds "$SEEDS"
        --variant rules_code,rental_v2)

log() { echo "$(date '+%F %T') $*" | tee -a "$LOG"; }
status() { echo "$*" > "$HOME/.horizon-bench/sft-loop.status"; log "STATUS $*"; }

export_data() {
  rm -rf "$OUT/data" && mkdir -p "$OUT/data"
  $PY scripts/export_sft.py --out "$OUT/data" --clean 120 --recovery 12 --no-think --format mlx-turns \
    --turns-per-conv 4 2>&1 | tail -2 | tee -a "$LOG"
}

lengths() {
  $MLX - "$OUT/data" "$BASE" <<'PY' 2>&1 | grep -v Warning | tee -a "$LOG"
import json, sys
from mlx_lm import load
_, tok = load(sys.argv[2])
for name in ("train.jsonl", "valid.jsonl"):
    n = sorted(len(tok.apply_chat_template(r["messages"], tools=r["tools"]))
               for r in map(json.loads, open(f"{sys.argv[1]}/{name}")))
    print(name, len(n), "tokens min/median/p95/max", n[0], n[len(n) // 2], n[int(len(n) * .95)], n[-1])
PY
}

fetch() {  # the MLX base model, from ModelScope (Hugging Face rate-limited this network with 429)
  [ -f "$BASE/config.json" ] && { log "fetch: $BASE present"; return 0; }
  [ -x "$HOME/code/hb-sft-venv/bin/modelscope" ] || $MLX -m pip install -q modelscope >>"$LOG" 2>&1
  local ms="$HOME/code/hb-sft-venv/bin/modelscope"
  mkdir -p "$MODELS"
  if $ms download --model mlx-community/Qwen3-1.7B-4bit --local_dir "$BASE" >>"$LOG" 2>&1 \
     && [ -f "$BASE/config.json" ]; then
    log "fetch: MLX build from ModelScope"; return 0
  fi
  rm -rf "$BASE"
  $ms download --model Qwen/Qwen3-1.7B --local_dir "$MODELS/Qwen3-1.7B" >>"$LOG" 2>&1 || { log "fetch failed"; return 1; }
  $MLX -m mlx_lm convert --hf-path "$MODELS/Qwen3-1.7B" --mlx-path "$BASE" -q >>"$LOG" 2>&1 || { log "convert failed"; return 1; }
  log "fetch: converted Qwen/Qwen3-1.7B to 4-bit MLX"
}

serve() {  # serve <port> [--adapter-path DIR]
  local port=$1; shift
  # scripts/mlx_serve.py: mlx_lm.server with a 1 GB buffer-cache cap, and a tool call with broken JSON passed on as a
  # malformed call instead of dropping the request. Run one MLX server at a time and not next to Ollama's 8B: on
  # the 24 GB M4 either combination ran out of Metal memory (reports/sft-loop/README.md, serving notes).
  $MLX scripts/mlx_serve.py 1 --model "$BASE" --port "$port" "$@" >>"$HOME/.horizon-bench/mlx-server.log" 2>&1 &
  SERVER=$!
  for _ in $(seq 1 180); do curl -sf --noproxy '*' "http://127.0.0.1:$port/v1/models" >/dev/null && return 0; sleep 2; done
  log "mlx server on $port did not come up"; return 1
}

smoke() {
  serve $PORT || return 1
  local r
  r=$(curl -s --noproxy '*' -m 300 "http://127.0.0.1:$PORT/v1/chat/completions" -H 'Content-Type: application/json' -d '{
    "model": "default_model", "max_tokens": 200, "temperature": 0,
    "messages": [{"role": "system", "content": "Use the tools. /no_think"},
                 {"role": "user", "content": "Look up room R-A1101."}],
    "tools": [{"type": "function", "function": {"name": "get_room", "description": "Read one room record",
               "parameters": {"type": "object", "properties": {"room_id": {"type": "string"}},
                              "required": ["room_id"]}}}]}')
  kill "$SERVER" 2>/dev/null; wait "$SERVER" 2>/dev/null
  echo "$r" | head -c 800 | tee -a "$LOG"; echo
  case "$r" in *'"tool_calls"'*get_room*) log "smoke: tool calls OK"; return 0 ;; esac
  log "smoke: no tool call in the response"; return 1
}

train() {
  local t0=$SECONDS
  $MLX -m mlx_lm lora --model "$BASE" --train --data "$OUT/data" --mask-prompt --batch-size 1 --num-layers 16 \
    --iters "$ITERS" --max-seq-length 16384 --grad-checkpoint --learning-rate 1e-4 --steps-per-report 20 \
    --steps-per-eval 100 --adapter-path "$OUT/adapter" --seed 0 2>&1 | grep -v Warning | tee -a "$LOG" | tail -12
  log "train: $((SECONDS - t0)) s for $ITERS iterations"
}

mlx_eval() {  # base | sft
  local tag=$1
  if [ "$tag" = sft ]; then serve $PORT --adapter-path "$OUT/adapter" || return 1; else serve $PORT || return 1; fi
  local t0=$SECONDS
  $HB run "${COMMON[@]}" --model default_model --base-url "http://127.0.0.1:$PORT/v1" \
    --name "local-rental-mlx-qwen3-1.7b-$tag" 2>&1 | tail -"$SEEDS" | tee -a "$LOG"
  log "mlx-eval $tag: $((SECONDS - t0)) s for $SEEDS runs"
  kill "$SERVER" 2>/dev/null; wait "$SERVER" 2>/dev/null
}

ollama_eval() {  # ollama_eval qwen3:4b
  local m=$1 tag
  tag=$(echo "$m" | tr ':./' '---')
  ollama pull "$m" >/dev/null 2>&1 || { log "ollama pull $m failed"; return 1; }
  printf 'FROM %s\nPARAMETER num_ctx 16384\n' "$m" >"/tmp/Modelfile-$tag"
  ollama create "hb-$tag" -f "/tmp/Modelfile-$tag" >/dev/null || return 1
  local t0=$SECONDS
  $HB run "${COMMON[@]}" --model "hb-$tag" --base-url http://127.0.0.1:11434/v1 --name "local-rental-$tag" 2>&1 \
    | tail -"$SEEDS" | tee -a "$LOG"
  log "ollama $m: $((SECONDS - t0)) s for $SEEDS runs"
}

wait_local() {
  while pgrep -f "hb run .*--name local-rental" >/dev/null; do sleep 60; done
}

case "${1:-}" in
  export) export_data ;;
  lengths) lengths ;;
  smoke) smoke ;;
  train) train ;;
  mlx-eval) mlx_eval "$2" ;;
  ollama) ollama_eval "$2" ;;
  fetch) fetch ;;
  mlxchain)
    status "mlx: fetch"; fetch || exit 1
    status "mlx: export"; [ -f "$OUT/data/train.jsonl" ] || export_data
    status "mlx: lengths"; lengths
    status "mlx: smoke"; smoke || { status "mlx: smoke failed"; exit 1; }
    status "mlx: train"; train
    status "mlx: waiting for local runs"; wait_local
    status "mlx: base"; mlx_eval base
    status "mlx: sft"; mlx_eval sft
    status "mlx: done" ;;
  chain)
    status "export"; export_data
    status "download and lengths"; lengths
    status "smoke"; smoke; ok=$?
    status "train"; train
    status "waiting for the qwen3:8b runs"; wait_local
    if [ $ok -eq 0 ]; then
      status "mlx base"; mlx_eval base
      status "mlx sft"; mlx_eval sft
    fi
    status "ollama qwen3:4b"; ollama_eval qwen3:4b
    status "ollama qwen3:1.7b"; ollama_eval qwen3:1.7b
    status "done" ;;
  *) sed -n 2,14p "$0"; exit 2 ;;
esac
