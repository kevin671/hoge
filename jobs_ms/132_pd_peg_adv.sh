#!/usr/bin/env bash
# TIMEOUT: 30h
# PegInsertionSide adversary (Policy Decorator code, paper settings: residual scale 0.002, 1M steps), run ALONE:
# it first waits until the StackCube BeT trainings of job 090 are gone, because the pod has about 7.65 CPUs
# and the two together ran at a third of the speed.
source "$REPO/agent/env_ms.sh"
cd "$WORK/pd" || exit 1
export PYTHONPATH="$WORK/pd:$PYTHONPATH"
python "$REPO/pdport/make.py" "$WORK/pd" || exit 2
L="$WORK/logs/${JOB_NAME}"; S="$MS_RUNS/pd"
while pgrep -f "bet_weighted.py .*--exp-name fast_" > /dev/null; do sleep 300; echo "-- $(date -u +%T) waiting for 090"; done
python online/scrim_bet.py --env-id PegInsertionSide-v2 --base-policy-ckpt checkpoints/bet_PegInsertionSide/checkpoints/best.pt --res-scale 0.002 --prog-explore 1 --total-timesteps 1000000 --eval-freq 100000 \
  --demo-path data/PegInsertionSide/trajectory.h5 --score-out "$S/peg_scores.npz" --exp-name scrim_adv > "${L}_adv_peg.log" 2>&1 &
pid=$!
F='BASE_EVAL|ADV_EVAL|SCORES|Q_EXPERT|Traceback|Error'
while kill -0 $pid 2>/dev/null; do sleep 600; echo "-- $(date -u +%T)"; grep -E "$F" "${L}_adv_peg.log" | cut -c1-200 | tail -1; tail -c 300 "${L}_adv_peg.log" | tr '\r' '\n' | tail -1 | cut -c1-160; done
wait $pid; rc=$?
grep -E "$F" -A2 "${L}_adv_peg.log" | cut -c1-240 | tail -40
exit $rc
