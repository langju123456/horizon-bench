#!/usr/bin/env bash
# Push scripts/rl/kaggle_main.py as a Kaggle script kernel (GPU T4 x2, Internet on), pinned to a commit.
# Runs on the user's Mac (through mac-bridge), where the Kaggle CLI and its token live.
#
#   bash scripts/rl/kaggle_push.sh <slug> <mode> [commit]
#     slug    kernel name, e.g. hb-arl-smoke (becomes <user>/<slug>)
#     mode    MODE in kaggle_main.py (smoke, ...)
#     commit  horizon-bench commit the kernel checks out (default: this checkout's HEAD)
# Env: KAGGLE_USER (default billina), KAGGLE_BIN (default kaggle on PATH, else ~/.local/bin/kaggle),
#      KERNEL_SOURCES (comma-separated <user>/<slug> whose outputs the kernel reads).
set -euo pipefail
SLUG="$1"; MODE="$2"
HERE="$(cd "$(dirname "$0")" && pwd)"
COMMIT="${3:-$(git -C "$HERE" rev-parse HEAD)}"
USER_="${KAGGLE_USER:-billina}"
KAGGLE="${KAGGLE_BIN:-$(command -v kaggle || echo "$HOME/.local/bin/kaggle")}"
BUILD="$(mktemp -d)/$SLUG"
mkdir -p "$BUILD"
sed -e "s/^MODE = \"smoke\"/MODE = \"$MODE\"/" -e "s/^COMMIT = \"main\"/COMMIT = \"$COMMIT\"/" \
  "$HERE/kaggle_main.py" > "$BUILD/main.py"
grep -q "^MODE = \"$MODE\"" "$BUILD/main.py" && grep -q "^COMMIT = \"$COMMIT\"" "$BUILD/main.py"
SOURCES="[]"
if [ -n "${KERNEL_SOURCES:-}" ]; then
  SOURCES="[$(echo "$KERNEL_SOURCES" | sed 's/[^,][^,]*/"&"/g')]"
fi
cat > "$BUILD/kernel-metadata.json" <<JSON
{
  "id": "$USER_/$SLUG",
  "title": "$SLUG",
  "code_file": "main.py",
  "language": "python",
  "kernel_type": "script",
  "is_private": true,
  "enable_gpu": true,
  "enable_tpu": false,
  "enable_internet": true,
  "dataset_sources": [],
  "competition_sources": [],
  "kernel_sources": $SOURCES,
  "model_sources": [],
  "machine_shape": "NvidiaTeslaT4"
}
JSON
echo "pushing $USER_/$SLUG mode=$MODE commit=$COMMIT"
"$KAGGLE" kernels push -p "$BUILD" 2>&1 | tail -3
sleep 15
"$KAGGLE" kernels status "$USER_/$SLUG" 2>&1 | tail -1
