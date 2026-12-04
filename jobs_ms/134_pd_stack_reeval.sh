#!/usr/bin/env bash
# TIMEOUT: 5h
# StackCube: re-evaluate saved checkpoints of job 093 (uniform vs weighted BeT) with 500 episodes each,
# because the 100-episode evaluations during training are too coarse (about +-5 points).
source "$REPO/agent/env_ms.sh"
cd "$WORK/pd" || exit 1
export PYTHONPATH="$WORK/pd:$PYTHONPATH"
python "$REPO/pdport/make.py" "$WORK/pd" || exit 2
L="$WORK/logs/${JOB_NAME}"
while pgrep -f "bet_weighted.py .*--exp-name s200_(uni|w)_s1" > /dev/null; do sleep 120; done
for run in s200_uni_s1 s200_w_s1; do
  d=$(ls -d output/*${run}* 2>/dev/null | tail -1); echo "## $run -> $d"; ls "$d/checkpoints" 2>/dev/null | tr '\n' ' '; echo
  for tag in 80000 140000 200000 best_eval_success_rate; do
    c="$d/checkpoints/$tag.pt"; [ -f "$c" ] || { echo "$run $tag: no checkpoint"; continue; }
    python online/scrim_bet.py --env-id StackCube-v0 --base-policy-ckpt "$c" --eval-only 500 --num-eval-envs 10 --seed 7 --exp-name reeval > "${L}_${run}_${tag}.log" 2>&1
    echo "$run $tag: $(grep -E 'BASE_EVAL|Traceback|Error' "${L}_${run}_${tag}.log" | tail -1 | cut -c1-160)"
  done
done
