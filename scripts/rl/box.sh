#!/usr/bin/env bash
# Run reports/agentic-rl stages on a rented GPU box over SSH, from the user's Mac (through mac-bridge).
#
#   bash scripts/rl/box.sh check                   GPUs, driver / CUDA version, Python, disk, network; writes hb.env
#   bash scripts/rl/box.sh start <mode> <commit>   run scripts/rl/stage_main.py detached on the box
#   bash scripts/rl/box.sh status [mode]           running or not, STATUS.md, the result JSON so far
#   bash scripts/rl/box.sh fetch [mode]            copy the box's out/ folder to the Mac, print the result JSON
#
# The box's login line, as the platform shows it ("ssh -p PORT root@HOST"), is in ~/.horizon-bench/gpu_host; the key
# is ~/.horizon-bench/gpu_ed25519 (its public half goes into the box's ~/.ssh/authorized_keys).
# Work lives under /root/autodl-tmp/hb when that data disk exists (AutoDL), else /root/hb.
set -uo pipefail
CMD="${1:?usage: box.sh check|start|status|fetch}"
LINE="$(cat "$HOME/.horizon-bench/gpu_host")"
PORT="$(echo "$LINE" | sed -n 's/.*-p[[:space:]]*\([0-9][0-9]*\).*/\1/p')"
DEST="$(echo "$LINE" | grep -o '[A-Za-z0-9._-]*@[A-Za-z0-9._-]*' | head -1)"
KEY="$HOME/.horizon-bench/gpu_ed25519"
SSH=(ssh -i "$KEY" -o StrictHostKeyChecking=accept-new -o ServerAliveInterval=30 -o ConnectTimeout=20 -p "${PORT:-22}" "$DEST")
LOCAL="$HOME/.horizon-bench/box"
ROOT_EXPR='$( [ -d /root/autodl-tmp ] && echo /root/autodl-tmp/hb || echo /root/hb )'

case "$CMD" in
  check)
    "${SSH[@]}" "bash -s" <<'REMOTE'
ROOT=$( [ -d /root/autodl-tmp ] && echo /root/autodl-tmp/hb || echo /root/hb ); mkdir -p $ROOT/work $ROOT/tmp $ROOT/models
echo "root: $ROOT"
nvidia-smi --query-gpu=index,name,memory.total,driver_version --format=csv
nvidia-smi | grep -o 'CUDA Version: [0-9.]*'
python --version; which python; df -h $ROOT | tail -1; free -g | head -2
[ -f /etc/network_turbo ] && echo "network_turbo: present" || echo "network_turbo: absent"
probe() { curl -s -o /dev/null -m 15 -w "%{http_code}" "$1"; }
echo "github (plain): $(probe https://github.com)"
echo "huggingface (plain): $(probe https://huggingface.co/api/models/Qwen/Qwen3-1.7B)"
echo "hf-mirror: $(probe https://hf-mirror.com/api/models/Qwen/Qwen3-1.7B)"
echo "pypi index: $(pip config list 2>/dev/null | head -2)"
ENV=$ROOT/hb.env; : > $ENV
echo "HB_WORK=$ROOT/work" >> $ENV; echo "HB_TMP=$ROOT/tmp" >> $ENV; echo "HB_MODELS=$ROOT/models" >> $ENV
echo "HB_DTYPE=bf16" >> $ENV
if [ "$(probe https://huggingface.co/api/models/Qwen/Qwen3-1.7B)" != "200" ]; then
  if [ -f /etc/network_turbo ]; then
    (source /etc/network_turbo >/dev/null 2>&1; echo "huggingface (turbo): $(probe https://huggingface.co/api/models/Qwen/Qwen3-1.7B)"; echo "github (turbo): $(probe https://github.com)")
  fi
  [ "$(probe https://hf-mirror.com/api/models/Qwen/Qwen3-1.7B)" = "200" ] && echo "HF_ENDPOINT=https://hf-mirror.com" >> $ENV
fi
echo "--- hb.env"; cat $ENV
REMOTE
    ;;
  start)
    MODE="${2:?mode}"; COMMIT="${3:?commit}"
    "${SSH[@]}" "bash -s" <<REMOTE
ROOT=$ROOT_EXPR; cd \$ROOT || exit 1
[ -f /etc/network_turbo ] && source /etc/network_turbo >/dev/null 2>&1
if [ -d tmp/horizon-bench/.git ]; then git -C tmp/horizon-bench fetch -q origin && git -C tmp/horizon-bench checkout -q $COMMIT
else git clone -q https://github.com/langju123456/horizon-bench tmp/horizon-bench && git -C tmp/horizon-bench checkout -q $COMMIT; fi || exit 1
[ -f tmp/installed ] && SKIP=1 || SKIP=0
set -a; . ./hb.env; set +a
HB_MODE=$MODE HB_COMMIT=$COMMIT HB_SKIP_INSTALL=\$SKIP nohup python tmp/horizon-bench/scripts/rl/stage_main.py \
  > work/stage_$MODE.log 2>&1 &
echo \$! > work/stage_$MODE.pid; sleep 5; echo "started $MODE at $COMMIT, pid \$(cat work/stage_$MODE.pid), skip_install=\$SKIP"
REMOTE
    ;;
  status)
    MODE="${2:-smoke}"
    "${SSH[@]}" "bash -s" <<REMOTE
ROOT=$ROOT_EXPR; cd \$ROOT
PID=\$(cat work/stage_$MODE.pid 2>/dev/null); if [ -n "\$PID" ] && kill -0 \$PID 2>/dev/null; then echo "running: pid \$PID"; else echo "not running"; fi
echo "--- STATUS.md"; cat work/STATUS.md 2>/dev/null
echo "--- tail of stage log"; tail -5 work/stage_$MODE.log 2>/dev/null
nvidia-smi --query-gpu=index,utilization.gpu,memory.used --format=csv,noheader
REMOTE
    ;;
  fetch)
    MODE="${2:-smoke}"
    mkdir -p "$LOCAL"
    ROOT="$("${SSH[@]}" "echo $ROOT_EXPR")"
    rsync -az --exclude '*.safetensors' -e "ssh -i $KEY -o StrictHostKeyChecking=accept-new -p ${PORT:-22}" \
      "$DEST:$ROOT/work/" "$LOCAL/work/" && echo "fetched to $LOCAL/work"
    echo "--- STATUS.md"; cat "$LOCAL/work/STATUS.md"
    echo "--- out/$MODE.json"; cat "$LOCAL/work/out/$MODE.json"
    ;;
  *) echo "unknown command $CMD"; exit 2 ;;
esac
