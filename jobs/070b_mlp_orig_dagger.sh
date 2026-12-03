#!/usr/bin/env bash
# TIMEOUT: 3h
# Re-run of the one run of job 070 that died at simulator start-up: per-step student, DAgger,
# released clearance. Same settings as in agent/three_mlp.sh.
set -o pipefail
source "$REPO/agent/env.sh"
cd "$RR" || exit 1
git -C "$REPO" rev-parse --short HEAD
python -m pil.run --tag orig_mlp_dagger_n1000 --teacher "$CKPT/rppo/factory_peg_hole/low/actor_chkpt.pt" --student mlp --clearance orig \
  --n-envs 512 --eval-every 5000 --batch 512 --method dagger --n-demos 500 --steps 20000 --rounds 10 --per-round 50 --steps-per-round 2000 --beta 0.5 \
  > "$WORK/logs/070b.log" 2>&1
code=$?
grep -E "\] step [0-9]+ \(|round [0-9]+: mixture|Traceback|Error" -A1 "$WORK/logs/070b.log" | cut -c1-300 | tail -40
exit $code
