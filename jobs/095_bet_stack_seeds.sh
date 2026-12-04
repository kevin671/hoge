#!/usr/bin/env bash
# TIMEOUT: 22h
# StackCube, uniform vs SCRIM-weighted BeT from scratch, seeds 2 and 3, 100k iterations each.
# Job 093 (seed 1): weighted was higher at all six checkpoints from 50k to 100k (54.0 vs 69.7 on average), then the
# gap closed (final 58 vs 57). This job tests whether the early advantage repeats over seeds.
source "$REPO/agent/env_ms.sh"
cd "$WORK/pd" || exit 1
export PYTHONPATH="$WORK/pd:$PYTHONPATH"
git -C "$REPO" rev-parse --short HEAD
python "$REPO/pdport/make.py" "$WORK/pd" || exit 2
L="$WORK/logs/${JOB_NAME}"; S="$MS_RUNS/pd"
[ -f "$S/stack_scores.npz" ] || { echo "no scores"; exit 3; }
T="--env-id StackCube-v0 --demo-path data/StackCube/trajectory.h5 --control-mode pd_ee_delta_pos --batch-size 4096 --lr 0.001 --total-iters 100000 --eval-freq 10000 --num-eval-episodes 100 --save-freq 20000 --log-freq 1000"
for s in 2 3; do
  python offline/bet_weighted.py $T --seed $s --exp-name s100_uni_s$s > "${L}_uni_s$s.log" 2>&1 & sleep 20
  python offline/bet_weighted.py $T --seed $s --exp-name s100_w_s$s --scores "$S/stack_scores.npz" --ess 44.7 > "${L}_w_s$s.log" 2>&1 & sleep 20
done
while [ -n "$(jobs -r)" ]; do sleep 300; echo "-- $(date -u +%T)"; for f in "${L}"_*_s[23].log; do echo "$(basename $f .log | sed 's/095_bet_stack_seeds_//'): iter $(grep -E '^[0-9]+ [0-9.e-]+$' "$f" | tail -1 | cut -c1-14) | $(grep -E 'EVAL iter' "$f" | sed 's/EVAL iter //; s/ success / /; s/ over.*//' | tr '\n' ';' | tail -c 260) $(grep -E 'Traceback|Error' "$f" | tail -1 | cut -c1-80)"; done; done
wait
echo "== all evaluations"
for f in "${L}"_*_s[23].log; do echo "## $(basename $f)"; grep -E "EVAL iter|Traceback|Error" -A2 "$f" | cut -c1-120; done
