#!/usr/bin/env bash
# TIMEOUT: 40m
# Tiny end-to-end run of the training script (offline phase, one DAgger round, weights on),
# only to catch bugs and to measure speed. The numbers themselves mean nothing.
source "$REPO/agent/env.sh"
cd "$RR" || exit 1
BC="$CKPT/bc/factory_peg_hole/low/actor_chkpt.pt"; RL="$CKPT/rppo/factory_peg_hole/low/actor_chkpt.pt"
python -m pil.run --tag smoke --teacher "$RL" --template "$BC" --clearance orig --n-envs 256 \
  --method dagger --n-demos 200 --steps 600 --eval-every 300 --rounds 1 --steps-per-round 200 --per-round 64 \
  --weight 10 > "$WORK/logs/040_py.log" 2>&1
code=$?
grep -v "Warning! Factory\|Gym has\|Please upgrade\|migration guide\|^\s*$\|~!~\|Cooking" "$WORK/logs/040_py.log" | cut -c1-900 | tail -80
echo "python exit code: $code"; exit $code
