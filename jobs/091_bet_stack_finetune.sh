#!/usr/bin/env bash
# TIMEOUT: 4h
# StackCube, Policy Decorator code: continue training the RELEASED Behavior Transformer (75.0% here)
# with uniform sampling vs SCRIM-weighted sampling. Short (20k iterations, lr 1e-4), two seeds each.
# The uniform runs are the control: any change that also appears there is not due to the weights.
source "$REPO/agent/env_ms.sh"
cd "$WORK/pd" || exit 1
export PYTHONPATH="$WORK/pd:$PYTHONPATH"
git -C "$REPO" rev-parse --short HEAD
python "$REPO/pdport/make.py" "$WORK/pd" || exit 2
L="$WORK/logs/${JOB_NAME}"; S="$MS_RUNS/pd"
[ -f "$S/stack_scores.npz" ] || { echo "no scores"; exit 3; }
T="--env-id StackCube-v0 --demo-path data/StackCube/trajectory.h5 --control-mode pd_ee_delta_pos --batch-size 4096 --lr 0.0001 --total-iters 20000 --eval-freq 5000 --num-eval-episodes 200 --save-freq 0 --log-freq 1000 --init-ckpt checkpoints/bet_StackCube/checkpoints/best.pt"
for s in 1 2; do
  python offline/bet_weighted.py $T --seed $s --exp-name ft_uni_s$s > "${L}_uni_s$s.log" 2>&1 & sleep 20
  python offline/bet_weighted.py $T --seed $s --exp-name ft_w_s$s --scores "$S/stack_scores.npz" --ess 44.7 > "${L}_w_s$s.log" 2>&1 & sleep 20
done
while [ -n "$(jobs -r)" ]; do sleep 180; echo "-- $(date -u +%T)"; for f in "${L}"_*.log; do echo "$(basename $f .log): $(grep -E 'EVAL iter|Traceback|Error' "$f" | cut -c1-90 | tail -1)"; done; done
wait
echo "== all evaluations"
for f in "${L}"_*.log; do echo "## $(basename $f)"; grep -E "INIT|FAST|WEIGHTS|EVAL iter|Traceback|Error" -A2 "$f" | cut -c1-160; done
