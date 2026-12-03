#!/usr/bin/env bash
# TIMEOUT: 5h
# (second version: faster adversary training, base-policy sanity check) SCRIM on PegInsertionSide (runs in the main lane, which is idle, next to the
# base-policy jobs in the ManiSkill lane). Base policy: the 39% MLP with 20 steps of history.
# Paper settings: disturbance bound 0.002, 1M adversary steps, ESS target 69.7%.
# Then uniform BC vs SCRIM-weighted BC, same settings as the base policy, 300 evaluation episodes.
source "$REPO/agent/env_ms.sh"
cd "$REPO" || exit 1
git rev-parse --short HEAD
L="$WORK/logs/${JOB_NAME}"
python -m ms.scrim --task peg --base "$MS_RUNS/peg_bc_h20/last.pt" --tag peg_scrim --eps 0.002 --steps 1000000 --ess 69.7 44.7 > "${L}_scrim.log" 2>&1 &
pid=$!
while kill -0 $pid 2>/dev/null; do sleep 300; grep -E "^\[[0-9:]+\]|Traceback|Error" "${L}_scrim.log" | cut -c1-260 | tail -2; done
wait $pid || { tail -30 "${L}_scrim.log" | cut -c1-300; exit 2; }
grep -E "^\[[0-9:]+\]" "${L}_scrim.log" | cut -c1-400 | tail -4
for s in 0 1; do
  python -m ms.bc --task peg --tag peg_uni_s$s --hist 20 --steps 100000 --eval-every 50000 --n-eval 300 --seed $s > "${L}_uni_s$s.log" 2>&1 & sleep 15
  python -m ms.bc --task peg --tag peg_scrimw_s$s --hist 20 --steps 100000 --eval-every 50000 --n-eval 300 --seed $s --weights "$MS_RUNS/peg_scrim/weights_ess69.7.npy" > "${L}_w_s$s.log" 2>&1 & sleep 15
done
wait
for f in "${L}"_uni_s*.log "${L}"_w_s*.log; do echo "## $f"; grep -E "^\[[0-9:]+\].*(step|ESS)|Traceback|Error" -A2 "$f" | cut -c1-300 | tail -4; done
