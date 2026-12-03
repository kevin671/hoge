#!/usr/bin/env bash
# TIMEOUT: 3h
# StackCube base policy with action chunks: predict the next K actions, execute them, look again.
# Longer training did not help the per-step policy (4-16%, job 115). Chunked policies are the
# usual remedy for demonstrations with pauses (and the success test needs the gripper to let go).
source "$REPO/agent/env_ms.sh"
cd "$REPO" || exit 1
git rev-parse --short HEAD
L="$WORK/logs/${JOB_NAME}"
run() { python -m ms.bc --tag "$1" "${@:2}" --task stack --steps 100000 --eval-every 25000 > "${L}_$1.log" 2>&1 & sleep 15; }
run stack_h20_c4  --hist 20 --chunk 4
run stack_h20_c8  --hist 20 --chunk 8
run stack_h20_c16 --hist 20 --chunk 16
run stack_h2_c8   --hist 2 --chunk 8
run stack_h1_c16  --hist 1 --chunk 16
while [ -n "$(jobs -r)" ]; do sleep 180; echo "---- $(date -u +%T)"; for f in "${L}"_*.log; do grep -E "^\[[0-9:]+\]|Traceback|Error" "$f" | cut -c1-330 | tail -1; done; done
wait
echo "==== all"; for f in "${L}"_*.log; do grep -E "^\[[0-9:]+\]|Traceback|Error" -A3 "$f" | cut -c1-360 | tail -8; done
