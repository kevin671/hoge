#!/usr/bin/env bash
# TIMEOUT: 3h
# Base policies with a Behavior Transformer (the paper's policy class), 20 steps of history.
# Paper: StackCube 68%, PegInsertion 26%. Two cluster counts each.
source "$REPO/agent/env_ms.sh"
cd "$REPO" || exit 1
git rev-parse --short HEAD
L="$WORK/logs/${JOB_NAME}"
run() { python -m ms.bc --tag "$1" "${@:2}" --policy bet --hist 20 --steps 100000 --eval-every 20000 --batch 256 > "${L}_$1.log" 2>&1 & sleep 15; }
run stack_bet_k64 --task stack --k 64
run stack_bet_k24 --task stack --k 24
run peg_bet_k64   --task peg --k 64
run peg_bet_k24   --task peg --k 24
while [ -n "$(jobs -r)" ]; do sleep 180; echo "---- $(date -u +%T)"; for f in "${L}"_*.log; do grep -E "^\[[0-9:]+\]|Traceback|Error" "$f" | cut -c1-330 | tail -1; done; done
wait
echo "==== all"; for f in "${L}"_*.log; do grep -E "^\[[0-9:]+\]|Traceback|Error" -A3 "$f" | cut -c1-360 | tail -8; done
n=$(grep -l BC_DONE "${L}"_*.log | wc -l); [ "$n" = 4 ]
