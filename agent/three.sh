#!/usr/bin/env bash
# Usage: three.sh <clearance> — BC, weighted BC and DAgger on one peg variant, run side by side.
# Same budget for all three: 40k gradient steps, 1000 episodes in total.
c="$1"
source "$REPO/agent/env.sh"
cd "$RR" || exit 1
BC="$CKPT/bc/factory_peg_hole/low/actor_chkpt.pt"; RL="$CKPT/rppo/factory_peg_hole/low/actor_chkpt.pt"
COMMON="--teacher $RL --template $BC --clearance $c --n-envs 512 --eval-every 5000"
L="$WORK/logs/${JOB_NAME}"
python -m pil.run --tag "demos_$c" $COMMON --n-demos 2000 --only-demos > "${L}_demos.log" 2>&1 || { tail -30 "${L}_demos.log"; exit 2; }
grep -E "^\[[0-9:]+\]" "${L}_demos.log" | cut -c1-200 | tail -6
python -m pil.run --tag "${c}_bc_n1000"     $COMMON --method offline --n-demos 1000 --steps 40000 > "${L}_bc.log" 2>&1 &
python -m pil.run --tag "${c}_wbc10_n1000"  $COMMON --method offline --n-demos 1000 --steps 40000 --weight 10 --start-delay 30 > "${L}_wbc.log" 2>&1 &
python -m pil.run --tag "${c}_dagger_n1000" $COMMON --method dagger --n-demos 500 --steps 20000 --rounds 10 --per-round 50 --steps-per-round 2000 --beta 0.5 --start-delay 60 > "${L}_dagger.log" 2>&1 &
while [ -n "$(jobs -r)" ]; do
  sleep 300
  echo "---- $(date -u +%T)"
  for f in bc wbc dagger; do grep -E "^\[[0-9:]+\].*(success|loss)|Traceback|Error" "${L}_$f.log" | cut -c1-330 | tail -1; done
done
wait
echo "==== evaluations"; for f in bc wbc dagger; do grep -E "\] step [0-9]+ \(|round [0-9]+: mixture|Traceback|Error" "${L}_$f.log" | cut -c1-330; done
grep -q RUN_DONE "${L}_bc.log" && grep -q RUN_DONE "${L}_wbc.log" && grep -q RUN_DONE "${L}_dagger.log"
