#!/usr/bin/env bash
# TIMEOUT: 30m
# The students' error on demonstration states stays near 11-13 mm, weighted or not. Is that a
# noise floor? Measure how much two copies of the teacher disagree at the same states.
set -o pipefail
source "$REPO/agent/env.sh"
cd "$RR" || exit 1
python -m pil.noise --teacher "$CKPT/rppo/factory_peg_hole/low/actor_chkpt.pt" --clearance orig --n-envs 512 > "$WORK/logs/055_py.log" 2>&1
code=$?
grep -E "^\[[0-9:]+\]|Traceback|Error" -A3 "$WORK/logs/055_py.log" | cut -c1-1500 | tail -25
exit $code
