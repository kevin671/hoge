#!/usr/bin/env bash
# TIMEOUT: 2h
# Base BC came out near 0% in job 112 (paper: 68% / 26% with a Behavior Transformer). Diagnose:
# (a) a floor on the observation scale (dimensions that are nearly constant in the demos were
#     being blown up at test time), (b) which sub-goals the policy reaches (grasp, place),
# (c) a wider network. Six runs side by side.
source "$REPO/agent/env_ms.sh"
cd "$REPO" || exit 1
git rev-parse --short HEAD
L="$WORK/logs/${JOB_NAME}"
run() { python -m ms.bc --tag "$1" "${@:2}" --steps 60000 --eval-every 20000 > "${L}_$1.log" 2>&1 & sleep 15; }
run stack_h1_std   --task stack --hist 1
run stack_h20_std  --task stack --hist 20
run stack_h2_wide  --task stack --hist 2 --width 1024 --depth 5
run peg_h1_std     --task peg --hist 1
run peg_h20_std    --task peg --hist 20
run peg_h2_wide    --task peg --hist 2 --width 1024 --depth 5
while [ -n "$(jobs -r)" ]; do sleep 120; echo "---- $(date -u +%T)"; for f in "${L}"_*.log; do grep -E "^\[[0-9:]+\]|Traceback|Error" "$f" | cut -c1-330 | tail -1; done; done
wait
echo "==== all"; for f in "${L}"_*.log; do grep -E "^\[[0-9:]+\]|Traceback|Error" -A3 "$f" | cut -c1-360 | tail -6; done
n=$(grep -l BC_DONE "${L}"_*.log | wc -l); [ "$n" = 6 ]
