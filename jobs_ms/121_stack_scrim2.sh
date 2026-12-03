#!/usr/bin/env bash
# TIMEOUT: 5h
# SCRIM on StackCube, second estimate: scores also from a critic without the entropy bonus
# (the soft critic's values in job 120 were around -3, outside the [-1, 0] the reward allows).
# Then weighted BC with the plain-critic weights, at two sharpness levels, three seeds each.
# The uniform runs of job 120 are the comparison.
source "$REPO/agent/env_ms.sh"
cd "$REPO" || exit 1
git rev-parse --short HEAD
L="$WORK/logs/${JOB_NAME}"
python -m ms.scrim --task stack --base "$MS_RUNS/stack_h20_c16/last.pt" --tag stack_scrim2 --eps 0.005 --steps 200000 --ess 44.7 72 > "${L}_scrim.log" 2>&1 &
pid=$!
while kill -0 $pid 2>/dev/null; do sleep 240; grep -E "^\[[0-9:]+\]|Traceback|Error" "${L}_scrim.log" | cut -c1-260 | tail -1; done
wait $pid || { tail -30 "${L}_scrim.log" | cut -c1-300; exit 2; }
grep -E "^\[[0-9:]+\]" "${L}_scrim.log" | cut -c1-500 | tail -3
for s in 0 1 2; do for e in 44.7 72; do
  python -m ms.bc --task stack --tag stack_plainw${e}_s$s --hist 20 --chunk 16 --steps 100000 --eval-every 50000 --n-eval 300 --seed $s --weights "$MS_RUNS/stack_scrim2/weights_plain_ess$e.npy" > "${L}_w${e}_s$s.log" 2>&1 & sleep 15
done; done
wait
for f in "${L}"_w*.log; do echo "## $f"; grep -E "^\[[0-9:]+\].*(step|ESS)|Traceback|Error" -A2 "$f" | cut -c1-330 | tail -4; done
