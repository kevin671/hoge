#!/usr/bin/env bash
# TIMEOUT: 8h
# SCRIM on the Policy Decorator code base (the released Behavior Transformer base policies and
# demonstration files; StackCube 974 demos, PegInsertionSide 986: the paper's numbers).
#  (a) evaluate the released base policies (paper: StackCube 68%, PegInsertion 26%)
#  (b) adversary + critic with their SAC, reward flipped, disturbance bound 0.005 (StackCube, 200k steps)
#      and 0.002 (PegInsertion, 1M steps, runs alongside)
#  (c) StackCube: Behavior Transformer trained with uniform sampling vs SCRIM-weighted sampling
#      (their README settings), two seeds each, evaluated every 10k iterations on 100 episodes.
source "$REPO/agent/env_ms.sh"
cd "$WORK/pd" || exit 1
export PYTHONPATH="$WORK/pd:$PYTHONPATH"
pip install -q "stable-baselines3==2.2.1" 2>&1 | tail -1
pip list 2>/dev/null | grep -i -E "^(gymnasium|numpy|stable|torch) "
python "$REPO/pdport/make.py" "$WORK/pd" || exit 2
L="$WORK/logs/${JOB_NAME}"; S="$MS_RUNS/pd"; mkdir -p "$S"
F='BASE_EVAL|ADV_EVAL|SCORES|Q_EXPERT|WEIGHTS|EVAL iter|Update best|Traceback|Error'
echo "== (a) released base policies"
python online/scrim_bet.py --env-id StackCube-v0 --base-policy-ckpt checkpoints/bet_StackCube/checkpoints/best.pt --eval-only 200 --num-eval-envs 10 --exp-name base_eval > "${L}_base_stack.log" 2>&1
grep -E "$F" -A4 "${L}_base_stack.log" | cut -c1-240 | tail -6
python online/scrim_bet.py --env-id PegInsertionSide-v2 --base-policy-ckpt checkpoints/bet_PegInsertionSide/checkpoints/best.pt --eval-only 200 --num-eval-envs 10 --exp-name base_eval > "${L}_base_peg.log" 2>&1
grep -E "$F" -A4 "${L}_base_peg.log" | cut -c1-240 | tail -6
echo "== (b) adversaries"
python online/scrim_bet.py --env-id PegInsertionSide-v2 --base-policy-ckpt checkpoints/bet_PegInsertionSide/checkpoints/best.pt --res-scale 0.002 --prog-explore 1 --total-timesteps 1000000 --eval-freq 100000 \
  --demo-path data/PegInsertionSide/trajectory.h5 --score-out "$S/peg_scores.npz" --exp-name scrim_adv > "${L}_adv_peg.log" 2>&1 &
pegpid=$!
python online/scrim_bet.py --env-id StackCube-v0 --base-policy-ckpt checkpoints/bet_StackCube/checkpoints/best.pt --res-scale 0.005 --prog-explore 1 --total-timesteps 200000 --eval-freq 20000 \
  --demo-path data/StackCube/trajectory.h5 --score-out "$S/stack_scores.npz" --exp-name scrim_adv > "${L}_adv_stack.log" 2>&1 &
pid=$!
while kill -0 $pid 2>/dev/null; do sleep 240; echo "-- $(date -u +%T)"; grep -E "$F" "${L}_adv_stack.log" | cut -c1-200 | tail -1; grep -E "$F" "${L}_adv_peg.log" | cut -c1-200 | tail -1; done
wait $pid; echo "stack adversary exit $?"
grep -E "$F" -A6 "${L}_adv_stack.log" | cut -c1-300 | tail -16
[ -f "$S/stack_scores.npz" ] || { tail -20 "${L}_adv_stack.log" | cut -c1-300; exit 3; }
echo "== (c) uniform vs weighted Behavior Transformer on StackCube"
T="--env-id StackCube-v0 --demo-path data/StackCube/trajectory.h5 --control-mode pd_ee_delta_pos --batch-size 4096 --lr 0.001 --eval-freq 10000 --num-eval-episodes 100 --save-freq 0"
for s in 1 2; do
  python offline/bet_weighted.py $T --seed $s --exp-name uni_s$s > "${L}_bet_uni_s$s.log" 2>&1 & sleep 20
  python offline/bet_weighted.py $T --seed $s --exp-name w_s$s --scores "$S/stack_scores.npz" --ess 44.7 > "${L}_bet_w_s$s.log" 2>&1 & sleep 20
done
while [ "$(jobs -r | grep -c bet_weighted)" -gt 0 ]; do sleep 300; echo "-- $(date -u +%T)"; for f in "${L}"_bet_*.log; do echo "$(basename $f): $(grep -E "$F" "$f" | cut -c1-120 | tail -1)"; done; grep -E "$F" "${L}_adv_peg.log" | cut -c1-160 | tail -1; done
echo "== all evaluations"
for f in "${L}"_bet_*.log; do echo "## $(basename $f)"; grep -E "WEIGHTS|EVAL iter|Traceback|Error" -A2 "$f" | cut -c1-160; done
wait $pegpid; echo "peg adversary exit $?"; grep -E "$F" -A6 "${L}_adv_peg.log" | cut -c1-300 | tail -14
