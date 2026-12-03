#!/usr/bin/env bash
# TIMEOUT: 3h
# (re-run of 110 after the demo conversion was fixed) SCRIM reproduction, step 2: base BC policies. Target from the paper (Behavior Transformer with
# 20 steps of history): StackCube 68%, PegInsertion 26%. Here: a deterministic MLP, with 1 step and
# with 20 steps of history, to see which is closer. Four runs side by side; evaluation on CPU.
source "$REPO/agent/env_ms.sh"
cd "$REPO" || exit 1
git rev-parse --short HEAD
L="$WORK/logs/${JOB_NAME}"
for t in stack peg; do for h in 1 20; do
  python -m ms.bc --task $t --tag ${t}_bc_h$h --hist $h --steps 100000 --eval-every 25000 > "${L}_${t}_h$h.log" 2>&1 &
  sleep 5
done; done
while [ -n "$(jobs -r)" ]; do sleep 120; echo "---- $(date -u +%T)"; for f in "${L}"_*.log; do grep -E "^\[[0-9:]+\]|Traceback|Error" "$f" | cut -c1-200 | tail -1; done; done
wait
echo "==== all"; for f in "${L}"_*.log; do echo "## $f"; grep -E "^\[[0-9:]+\]|Traceback|Error" -A3 "$f" | cut -c1-240 | tail -12; done
n=$(grep -l BC_DONE "${L}"_*.log | wc -l); [ "$n" = 4 ]
