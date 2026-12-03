#!/usr/bin/env bash
# Status of a kernel and, once it has finished, its STATUS.md and result JSON on stdout (for mac-bridge's log).
#   bash scripts/rl/kaggle_fetch.sh <slug> <mode> [dest]
set -uo pipefail
SLUG="$1"; MODE="$2"
USER_="${KAGGLE_USER:-billina}"
KAGGLE="${KAGGLE_BIN:-$(command -v kaggle || echo "$HOME/.local/bin/kaggle")}"
DEST="${3:-$HOME/.horizon-bench/kaggle/$SLUG}"
STATUS_LINE="$("$KAGGLE" kernels status "$USER_/$SLUG" 2>&1 | tail -1)"
echo "status: $STATUS_LINE"
case "$STATUS_LINE" in
  *RUNNING*|*QUEUED*) exit 0 ;;
esac
rm -rf "$DEST" && mkdir -p "$DEST"
"$KAGGLE" kernels output "$USER_/$SLUG" -p "$DEST" -o 2>&1 | tail -2
echo "--- files"; (cd "$DEST" && find . -type f -size -50M | sort | head -80)
echo "--- STATUS.md"; cat "$DEST/STATUS.md" 2>/dev/null
echo "--- out/$MODE.json"; cat "$DEST/out/$MODE.json" 2>/dev/null
