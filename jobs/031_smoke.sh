#!/usr/bin/env bash
# TIMEOUT: 40m
# Simulator smoke test, second try: no graphics device (Vulkan is not usable in this container).
source "$REPO/agent/env.sh"
cd "$RR" || exit 1
BC="$CKPT/bc/factory_peg_hole/low/actor_chkpt.pt"; RL="$CKPT/rppo/factory_peg_hole/low/actor_chkpt.pt"
python -m pil.evalpol --ckpt "$RL" "$BC" --tag teacher bc50 --clearance orig --n-envs 128 --rounds 1 --verbose > "$WORK/logs/031_py.log" 2>&1
code=$?
grep -v "Warning! Factory\|Gym has\|Please upgrade\|migration guide\|^\s*$" "$WORK/logs/031_py.log" | cut -c1-700 | tail -120
echo "python exit code: $code"
nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader
exit $code
