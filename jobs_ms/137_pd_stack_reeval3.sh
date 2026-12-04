#!/usr/bin/env bash
# TIMEOUT: 8h
# StackCube: re-evaluate the checkpoints of job 095 (seeds 2 and 3, uniform vs weighted) with 500 episodes each.
source "$REPO/agent/env_ms.sh"
cd "$WORK/pd" || exit 1
export PYTHONPATH="$WORK/pd:$PYTHONPATH"
python "$REPO/pdport/make.py" "$WORK/pd" || exit 2
L="$WORK/logs/${JOB_NAME}"
while pgrep -f "bet_weighted.py .*--exp-name s100_" > /dev/null; do sleep 120; done
for tag in 80000 100000 60000; do
  for run in s100_uni_s2 s100_w_s2 s100_uni_s3 s100_w_s3; do
    d=$(ls -d output/*/*/*_${run} 2>/dev/null | tail -1); c="$d/checkpoints/$tag.pt"
    [ -f "$c" ] || { echo "$run $tag: no checkpoint ($d)"; continue; }
    python online/scrim_bet.py --env-id StackCube-v0 --base-policy-ckpt "$c" --eval-only 500 --num-eval-envs 10 --seed 7 --exp-name reeval > "${L}_${run}_${tag}.log" 2>&1
    echo "$run $tag: $(grep -E 'BASE_EVAL|Traceback|Error' "${L}_${run}_${tag}.log" | tail -1 | cut -c1-160)"
  done
done
