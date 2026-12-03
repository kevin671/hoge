#!/usr/bin/env bash
# TIMEOUT: 8h
# StackCube, Policy Decorator code: Behavior Transformer with uniform sampling vs SCRIM-weighted
# sampling, two seeds each (README settings). Same as part (c) of job 131, but with a fast batch
# loader: the original builds every 4096-window batch from Python-level slices, which took more
# than 35 minutes per 10k iterations with four runs sharing the GPU.
source "$REPO/agent/env_ms.sh"
cd "$WORK/pd" || exit 1
export PYTHONPATH="$WORK/pd:$PYTHONPATH"
git -C "$REPO" rev-parse --short HEAD
python "$REPO/pdport/make.py" "$WORK/pd" || exit 2
L="$WORK/logs/${JOB_NAME}"; S="$MS_RUNS/pd"
[ -f "$S/stack_scores.npz" ] || { echo "no scores"; exit 3; }
T="--env-id StackCube-v0 --demo-path data/StackCube/trajectory.h5 --control-mode pd_ee_delta_pos --batch-size 4096 --lr 0.001 --eval-freq 20000 --num-eval-episodes 100 --save-freq 0 --log-freq 2000"
for s in 1 2; do
  python offline/bet_weighted.py $T --seed $s --exp-name fast_uni_s$s > "${L}_uni_s$s.log" 2>&1 & sleep 20
  python offline/bet_weighted.py $T --seed $s --exp-name fast_w_s$s --scores "$S/stack_scores.npz" --ess 44.7 > "${L}_w_s$s.log" 2>&1 & sleep 20
done
while [ -n "$(jobs -r)" ]; do sleep 240; echo "-- $(date -u +%T)"; for f in "${L}"_*.log; do echo "$(basename $f .log | sed 's/090_bet_stack_fast_//'): iter $(grep -E '^[0-9]+ [0-9.e-]+$' "$f" | tail -1) | $(grep -E 'EVAL iter|Traceback|Error' "$f" | cut -c1-80 | tail -1)"; done; done
wait
echo "== all evaluations"
for f in "${L}"_*.log; do echo "## $(basename $f)"; grep -E "FAST|WEIGHTS|EVAL iter|Traceback|Error" -A2 "$f" | cut -c1-160; done
