#!/usr/bin/env bash
# TIMEOUT: 120m
# Stage 1: the two released policies (residual-RL teacher, BC from 50 human demos), evaluated on
# every peg variant. No training. Checks that (a) the peg variants load and behave, (b) the
# teacher still succeeds when the clearance is widened, (c) how a fixed policy's success depends
# on the clearance.
source "$REPO/agent/env.sh"
cd "$RR" || exit 1
BC="$CKPT/bc/factory_peg_hole/low/actor_chkpt.pt"; RL="$CKPT/rppo/factory_peg_hole/low/actor_chkpt.pt"
rc=0
for c in orig c0100 c0250 c0500 c1000 c2000; do
  python -m pil.evalpol --ckpt "$RL" "$BC" --tag teacher bc50 --clearance "$c" --n-envs 1024 --rounds 1 --save-traj > "$WORK/logs/041_$c.log" 2>&1 || rc=1
  grep -E "^\[[0-9:]+\]|Traceback|Error|error" "$WORK/logs/041_$c.log" | cut -c1-600 | tail -12
done
exit $rc
