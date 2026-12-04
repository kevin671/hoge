#!/usr/bin/env bash
# TIMEOUT: 8h
# StackCube: seed 1 (job 093) at 60k and 100k over 500 episodes, so all three seeds are compared at the same checkpoints.
source "$REPO/agent/env_ms.sh"
cd "$WORK/pd" || exit 1
export PYTHONPATH="$WORK/pd:$PYTHONPATH"
python "$REPO/pdport/make.py" "$WORK/pd" || exit 2
L="$WORK/logs/${JOB_NAME}"
for tag in 60000 100000; do
  for run in s200_uni_s1 s200_w_s1; do
    d=$(ls -d output/*/*/*_${run} 2>/dev/null | tail -1); c="$d/checkpoints/$tag.pt"
    [ -f "$c" ] || { echo "$run $tag: no checkpoint ($d)"; continue; }
    python online/scrim_bet.py --env-id StackCube-v0 --base-policy-ckpt "$c" --eval-only 500 --num-eval-envs 10 --seed 7 --exp-name reeval > "${L}_${run}_${tag}.log" 2>&1
    echo "$run $tag: $(grep -E 'BASE_EVAL|Traceback|Error' "${L}_${run}_${tag}.log" | tail -1 | cut -c1-160)"
  done
done
