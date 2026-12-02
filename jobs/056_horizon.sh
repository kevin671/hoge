#!/usr/bin/env bash
# TIMEOUT: 60m
# Is the open-loop chunk the bottleneck? Take the BC student trained in job 050 (trained to predict
# 32 steps) and execute only the first k steps of each prediction before replanning, k = 8, 4, 2, 1.
# No retraining. Also show why one run of job 060 crashed.
source "$REPO/agent/env.sh"
cd "$RR" || exit 1
echo "== tail of the crashed run in 060"; grep -v "Warning! Factory\|carb\|^\s*$" "$WORK/logs/060_c0500_three_wbc.log" 2>/dev/null | tail -25 | cut -c1-300
for t in orig_bc_n1000 orig_dagger_n1000 orig_wbc10_n1000; do
  python -m pil.evalpol --ckpt "$RUNS/$t/last.pt" --tag "$t" --clearance orig --n-envs 512 --action-horizon 8 4 2 1 > "$WORK/logs/056_$t.log" 2>&1
  echo "exit $?"; grep -E "^\[[0-9:]+\].*(round 0|loaded)|Traceback|Error" -A2 "$WORK/logs/056_$t.log" | cut -c1-260 | tail -16
done
ls "$RESULT_DIR" | wc -l
