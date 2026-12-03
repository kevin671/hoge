#!/usr/bin/env bash
# Usage: three_mlp.sh <clearance>
# Per-step deterministic students (no action chunks): plain BC, weighted BC (x4 and x11 on the
# windows around the insertion) and DAgger, side by side. Same budget for all: 40k gradient
# steps, 1000 episodes in total. Starts are staggered because Isaac Gym can fail when several
# processes initialise in the same second.
c="$1"
set -o pipefail
source "$REPO/agent/env.sh"
cd "$RR" || exit 1
git -C "$REPO" rev-parse --short HEAD
RL="$CKPT/rppo/factory_peg_hole/low/actor_chkpt.pt"
COMMON="--teacher $RL --student mlp --clearance $c --n-envs 512 --eval-every 5000 --batch 512"
L="$WORK/logs/${JOB_NAME}"
python -m pil.run --tag "demos_$c" $COMMON --n-demos 2000 --only-demos > "${L}_demos.log" 2>&1 || { tail -30 "${L}_demos.log"; exit 2; }
grep -E "^\[[0-9:]+\]" "${L}_demos.log" | cut -c1-200 | tail -4
python -m pil.run --tag "${c}_mlp_bc_n1000"     $COMMON --method offline --n-demos 1000 --steps 40000 > "${L}_bc.log" 2>&1 &
python -m pil.run --tag "${c}_mlp_wbc3_n1000"   $COMMON --method offline --n-demos 1000 --steps 40000 --weight 3 --start-delay 30 > "${L}_wbc3.log" 2>&1 &
python -m pil.run --tag "${c}_mlp_wbc10_n1000"  $COMMON --method offline --n-demos 1000 --steps 40000 --weight 10 --start-delay 60 > "${L}_wbc10.log" 2>&1 &
python -m pil.run --tag "${c}_mlp_dagger_n1000" $COMMON --method dagger --n-demos 500 --steps 20000 --rounds 10 --per-round 50 --steps-per-round 2000 --beta 0.5 --start-delay 90 > "${L}_dagger.log" 2>&1 &
while [ -n "$(jobs -r)" ]; do
  sleep 240
  echo "---- $(date -u +%T)"
  for f in bc wbc3 wbc10 dagger; do grep -E "^\[[0-9:]+\].*(success|loss)|Traceback|Error" "${L}_$f.log" | cut -c1-300 | tail -1; done
done
wait
echo "==== evaluations"; for f in bc wbc3 wbc10 dagger; do grep -E "\] step [0-9]+ \(|round [0-9]+: mixture|Traceback|Error" -A1 "${L}_$f.log" | cut -c1-300; done
ok=0; for f in bc wbc3 wbc10 dagger; do grep -q RUN_DONE "${L}_$f.log" || { echo "NOT DONE: $f"; tail -15 "${L}_$f.log" | cut -c1-300; ok=1; }; done
exit $ok
