#!/usr/bin/env bash
# TIMEOUT: 4h
# StackCube: SCRIM weighting made no difference for our base policy (uniform 56.6%, weighted 55.0%,
# three seeds, job 120). Our base fits the demonstrations almost exactly, so there may be no error at
# critical demo states left to remove (the paper's own explanation for PegInsertion).
# (1) Measure it: action error vs criticality on the demos, uniform vs weighted (paper's Figure 4).
# (2) Compare uniform vs weighted where the policy cannot fit the demos exactly:
#     a small network, a short training run, and 200 demonstrations. Two seeds each, 300 episodes.
source "$REPO/agent/env_ms.sh"
cd "$REPO" || exit 1
git rev-parse --short HEAD
L="$WORK/logs/${JOB_NAME}"
W="$MS_RUNS/stack_scrim/weights_ess44.7.npy"
echo "== action error vs criticality (soft scores of job 120)"
python -m ms.fig4 "$MS_RUNS/stack_scrim/scores.npy" stack_uni_s0 stack_uni_s1 stack_uni_s2 stack_scrimw_s0 stack_scrimw_s1 stack_scrimw_s2
run() { python -m ms.bc --task stack --hist 20 --chunk 16 --eval-every 1000000 --n-eval 300 --tag "$1" "${@:2}" > "${L}_$1.log" 2>&1 & sleep 12; }
for s in 0 1; do
  run small_uni_s$s  --width 128 --depth 2 --steps 50000 --seed $s
  run small_w_s$s    --width 128 --depth 2 --steps 50000 --seed $s --weights "$W"
  run short_uni_s$s  --steps 10000 --seed $s
  run short_w_s$s    --steps 10000 --seed $s --weights "$W"
  run few_uni_s$s    --n-demos 200 --steps 50000 --seed $s
  run few_w_s$s      --n-demos 200 --steps 50000 --seed $s --weights "$W"
done
wait
for f in "${L}"_*.log; do grep -E "^\[[0-9:]+\].*step|Traceback|Error" -A2 "$f" | cut -c1-260 | tail -2; done
echo "== action error vs criticality, new runs"
python -m ms.fig4 "$MS_RUNS/stack_scrim/scores.npy" small_uni_s0 small_w_s0 short_uni_s0 short_w_s0 few_uni_s0 few_w_s0 small_uni_s1 small_w_s1 short_uni_s1 short_w_s1
