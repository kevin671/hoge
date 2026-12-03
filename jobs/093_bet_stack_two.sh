#!/usr/bin/env bash
# TIMEOUT: 26h
# StackCube, Policy Decorator code. (a) Paper Fig. 4 for the RELEASED Behavior Transformer: action error at
# each demonstration state vs SCRIM criticality (paper: Spearman 0.18). (b) Uniform vs SCRIM-weighted BeT
# from scratch, ONE seed each: the A40 gives about 400 iterations/min in total at batch 4096 (N023), so four
# runs of 200k would take 33 h; two take about 17 h. Checkpoints every 20k so nothing is lost at a kill.
source "$REPO/agent/env_ms.sh"
cd "$WORK/pd" || exit 1
export PYTHONPATH="$WORK/pd:$PYTHONPATH"
git -C "$REPO" rev-parse --short HEAD
python "$REPO/pdport/make.py" "$WORK/pd" || exit 2
L="$WORK/logs/${JOB_NAME}"; S="$MS_RUNS/pd"
[ -f "$S/stack_scores.npz" ] || { echo "no scores"; exit 3; }
B="--env-id StackCube-v0 --demo-path data/StackCube/trajectory.h5 --control-mode pd_ee_delta_pos"
echo "== (a) released policy: action error vs criticality"
python offline/bet_weighted.py $B --scores "$S/stack_scores.npz" --init-ckpt checkpoints/bet_StackCube/checkpoints/best.pt --err-out "$S/stack_err_released.npz" --exp-name err > "${L}_err.log" 2>&1
grep -E "INIT|ERR|Traceback|Error" -A3 "${L}_err.log" | cut -c1-200
echo "== (b) training"
T="$B --batch-size 4096 --lr 0.001 --eval-freq 10000 --num-eval-episodes 100 --save-freq 20000 --log-freq 1000"
python offline/bet_weighted.py $T --seed 1 --exp-name s200_uni_s1 > "${L}_uni_s1.log" 2>&1 & sleep 20
python offline/bet_weighted.py $T --seed 1 --exp-name s200_w_s1 --scores "$S/stack_scores.npz" --ess 44.7 > "${L}_w_s1.log" 2>&1 &
while [ -n "$(jobs -r)" ]; do sleep 300; echo "-- $(date -u +%T)"; for f in "${L}"_uni_s1.log "${L}"_w_s1.log; do echo "$(basename $f .log | sed 's/093_bet_stack_two_//'): iter $(grep -E '^[0-9]+ [0-9.e-]+$' "$f" | tail -1 | cut -c1-14) | $(grep -E 'EVAL iter' "$f" | sed 's/EVAL iter //; s/ success / /; s/ over.*//' | tr '\n' ';' | tail -c 230) $(grep -E 'Traceback|Error' "$f" | tail -1 | cut -c1-80)"; done; done
wait
echo "== all evaluations"
for f in "${L}"_uni_s1.log "${L}"_w_s1.log; do echo "## $(basename $f)"; grep -E "FAST|WEIGHTS|EVAL iter|Traceback|Error" -A2 "$f" | cut -c1-160; done
