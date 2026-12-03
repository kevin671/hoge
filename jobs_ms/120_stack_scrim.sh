#!/usr/bin/env bash
# TIMEOUT: 5h
# SCRIM on StackCube. Base policy: MLP, 20 steps of history, chunks of 16 (56% at 50k steps in
# job 116; the paper's base is 68%). Paper settings: disturbance bound 0.005, 200k adversary steps,
# ESS target 44.7%. Then uniform BC vs SCRIM-weighted BC with the base policy's settings,
# three seeds each, 300 evaluation episodes.
source "$REPO/agent/env_ms.sh"
cd "$REPO" || exit 1
git rev-parse --short HEAD
L="$WORK/logs/${JOB_NAME}"
python -m ms.scrim --task stack --base "$MS_RUNS/stack_h20_c16/last.pt" --tag stack_scrim --eps 0.005 --steps 200000 --ess 44.7 25.2 > "${L}_scrim.log" 2>&1 &
pid=$!
while kill -0 $pid 2>/dev/null; do sleep 240; grep -E "^\[[0-9:]+\]|Traceback|Error" "${L}_scrim.log" | cut -c1-260 | tail -1; done
wait $pid || { tail -30 "${L}_scrim.log" | cut -c1-300; exit 2; }
grep -E "^\[[0-9:]+\]" "${L}_scrim.log" | cut -c1-500 | tail -3
for s in 0 1 2; do
  python -m ms.bc --task stack --tag stack_uni_s$s --hist 20 --chunk 16 --steps 100000 --eval-every 50000 --n-eval 300 --seed $s > "${L}_uni_s$s.log" 2>&1 & sleep 15
  python -m ms.bc --task stack --tag stack_scrimw_s$s --hist 20 --chunk 16 --steps 100000 --eval-every 50000 --n-eval 300 --seed $s --weights "$MS_RUNS/stack_scrim/weights_ess44.7.npy" > "${L}_w_s$s.log" 2>&1 & sleep 15
done
wait
for f in "${L}"_uni_s*.log "${L}"_w_s*.log; do echo "## $f"; grep -E "^\[[0-9:]+\].*(step|ESS)|Traceback|Error" -A2 "$f" | cut -c1-330 | tail -4; done
