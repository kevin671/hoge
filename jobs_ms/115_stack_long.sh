#!/usr/bin/env bash
# TIMEOUT: 4h
# StackCube base policy: the MLP with 20 steps of history was still improving at 60k steps (14%).
# Train longer, in three sizes of data, to get a base policy in the 30-70% range.
source "$REPO/agent/env_ms.sh"
cd "$REPO" || exit 1
git rev-parse --short HEAD
L="$WORK/logs/${JOB_NAME}"
run() { python -m ms.bc --tag "$1" "${@:2}" --task stack --hist 20 --eval-every 50000 > "${L}_$1.log" 2>&1 & sleep 15; }
run stack_h20_300k --steps 300000
run stack_h20_300k_wide --steps 300000 --width 1024 --depth 5
run stack_h20_300k_lr1e4 --steps 300000 --lr 1e-4
while [ -n "$(jobs -r)" ]; do sleep 240; echo "---- $(date -u +%T)"; for f in "${L}"_*.log; do grep -E "^\[[0-9:]+\]|Traceback|Error" "$f" | cut -c1-330 | tail -1; done; done
wait
echo "==== all"; for f in "${L}"_*.log; do grep -E "^\[[0-9:]+\]|Traceback|Error" -A3 "$f" | cut -c1-360 | tail -8; done
