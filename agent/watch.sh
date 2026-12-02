#!/usr/bin/env bash
# Stable outer loop. All logic lives in step.sh, which is re-read on every pass,
# so the runner picks up fixes pushed to the repository without a restart.
REPO="$(cd "$(dirname "$0")/.." && pwd)"
export REPO
export WORK="${WORK:-/workspace/pil}"
mkdir -p "$WORK/logs"
while true; do
  [ -f "$REPO/agent/STOP" ] && { echo "STOP file found, exiting"; exit 0; }
  bash "$REPO/agent/step.sh"
  sleep "${POLL_SECONDS:-45}"
done
