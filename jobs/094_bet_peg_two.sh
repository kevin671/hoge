#!/usr/bin/env bash
# TIMEOUT: 26h
# PegInsertionSide, Policy Decorator code (README settings: --n-embedding 256, other defaults): uniform vs
# SCRIM-weighted BeT from scratch, one seed each. Paper Table 1: 26.0 vs 25.0 (weighting does not help here).
source "$REPO/agent/env_ms.sh"
cd "$WORK/pd" || exit 1
export PYTHONPATH="$WORK/pd:$PYTHONPATH"
git -C "$REPO" rev-parse --short HEAD
python "$REPO/pdport/make.py" "$WORK/pd" || exit 2
L="$WORK/logs/${JOB_NAME}"; S="$MS_RUNS/pd"
[ -f "$S/peg_scores.npz" ] || { echo "no scores"; exit 3; }
T="--env-id PegInsertionSide-v2 --demo-path data/PegInsertionSide/trajectory.h5 --n-embedding 256 --eval-freq 10000 --num-eval-episodes 100 --save-freq 20000 --log-freq 1000"
python offline/bet_weighted.py $T --seed 1 --exp-name s200_peg_uni_s1 > "${L}_uni_s1.log" 2>&1 & sleep 20
python offline/bet_weighted.py $T --seed 1 --exp-name s200_peg_w_s1 --scores "$S/peg_scores.npz" --ess 69.7 > "${L}_w_s1.log" 2>&1 &
while [ -n "$(jobs -r)" ]; do sleep 300; echo "-- $(date -u +%T)"; for f in "${L}"_uni_s1.log "${L}"_w_s1.log; do echo "$(basename $f .log | sed 's/094_bet_peg_two_//'): iter $(grep -E '^[0-9]+ [0-9.e-]+$' "$f" | tail -1 | cut -c1-14) | $(grep -E 'EVAL iter' "$f" | sed 's/EVAL iter //; s/ success / /; s/ over.*//' | tr '\n' ';' | tail -c 400) $(grep -E 'Traceback|Error' "$f" | tail -1 | cut -c1-80)"; done; done
wait
echo "== all evaluations"
for f in "${L}"_uni_s1.log "${L}"_w_s1.log; do echo "## $(basename $f)"; grep -E "FAST|WEIGHTS|EVAL iter|Traceback|Error" -A2 "$f" | cut -c1-160; done
