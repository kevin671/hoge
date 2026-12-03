#!/usr/bin/env bash
# TIMEOUT: 1h
# PegInsertionSide, released Behavior Transformer: action error at each demonstration state vs SCRIM criticality
# (paper Fig. 4: Spearman -0.07, i.e. the base policy is already accurate at critical states). Runs after 132.
source "$REPO/agent/env_ms.sh"
cd "$WORK/pd" || exit 1
export PYTHONPATH="$WORK/pd:$PYTHONPATH"
python "$REPO/pdport/make.py" "$WORK/pd" || exit 2
L="$WORK/logs/${JOB_NAME}"; S="$MS_RUNS/pd"
[ -f "$S/peg_scores.npz" ] || { echo "no peg scores"; exit 3; }
python offline/bet_weighted.py --env-id PegInsertionSide-v2 --demo-path data/PegInsertionSide/trajectory.h5 --n-embedding 256 \
  --scores "$S/peg_scores.npz" --ess 69.7 --init-ckpt checkpoints/bet_PegInsertionSide/checkpoints/best.pt --err-out "$S/peg_err_released.npz" --exp-name err_peg > "${L}.log" 2>&1
rc=$?
grep -E "INIT|WEIGHTS|ERR|Traceback|Error" -A3 "${L}.log" | cut -c1-220
exit $rc
