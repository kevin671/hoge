#!/usr/bin/env bash
# TIMEOUT: 5h
# Stage 2: released clearance (about 0.1 mm per side), same teacher, same student architecture,
# same number of gradient steps (40k) and the same total number of episodes (1000):
#   bc     : plain BC on 1000 teacher demos
#   wbc10  : same data, weight 1+10 on the windows around the insertion
#   dagger : 500 teacher demos (20k steps), then 10 rounds x 50 on-policy episodes labelled by the teacher
# The three runs share the GPU and run at the same time.
source "$REPO/agent/env.sh"
cd "$RR" || exit 1
BC="$CKPT/bc/factory_peg_hole/low/actor_chkpt.pt"; RL="$CKPT/rppo/factory_peg_hole/low/actor_chkpt.pt"
COMMON="--teacher $RL --template $BC --clearance orig --n-envs 512 --eval-every 5000"
python -m pil.run --tag demos_orig $COMMON --n-demos 2000 --only-demos > "$WORK/logs/050_demos.log" 2>&1 || { tail -30 "$WORK/logs/050_demos.log"; exit 2; }
grep -E "^\[[0-9:]+\]" "$WORK/logs/050_demos.log" | cut -c1-300 | tail -8
python -m pil.run --tag orig_bc_n1000     $COMMON --method offline --n-demos 1000 --steps 40000 > "$WORK/logs/050_bc.log" 2>&1 &
python -m pil.run --tag orig_wbc10_n1000  $COMMON --method offline --n-demos 1000 --steps 40000 --weight 10 > "$WORK/logs/050_wbc.log" 2>&1 &
python -m pil.run --tag orig_dagger_n1000 $COMMON --method dagger --n-demos 500 --steps 20000 --rounds 10 --per-round 50 --steps-per-round 2000 --beta 0.5 > "$WORK/logs/050_dagger.log" 2>&1 &
while [ -n "$(jobs -r)" ]; do
  sleep 120
  echo "---- $(date -u +%T)"
  for f in bc wbc dagger; do grep -E "^\[[0-9:]+\]|Traceback|Error" "$WORK/logs/050_$f.log" | cut -c1-420 | tail -2; done
done
wait
echo "==== final lines"; for f in bc wbc dagger; do grep -E "^\[[0-9:]+\]|Traceback|Error" "$WORK/logs/050_$f.log" | cut -c1-500 | tail -14; done
grep -q RUN_DONE "$WORK/logs/050_bc.log" && grep -q RUN_DONE "$WORK/logs/050_wbc.log" && grep -q RUN_DONE "$WORK/logs/050_dagger.log"
