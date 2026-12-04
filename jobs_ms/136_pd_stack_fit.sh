#!/usr/bin/env bash
# TIMEOUT: 1h
# StackCube: did SCRIM weighting change WHERE the policy is accurate? For the uniform and the weighted BeT of job 093
# (checkpoints 80k and 200k), action error at each demonstration state, split by criticality. If the weighted policy
# is more accurate at critical states but success is the same (135: 68.6 vs 70.8, 54.6 vs 54.6 over 500 episodes),
# then accuracy at critical demonstration states is not what limits success here.
source "$REPO/agent/env_ms.sh"
cd "$WORK/pd" || exit 1
export PYTHONPATH="$WORK/pd:$PYTHONPATH"
python "$REPO/pdport/make.py" "$WORK/pd" || exit 2
L="$WORK/logs/${JOB_NAME}"; S="$MS_RUNS/pd"
for run in s200_uni_s1 s200_w_s1; do
  d=$(ls -d output/*/*/*_${run} 2>/dev/null | tail -1)
  for tag in 80000 200000; do
    python offline/bet_weighted.py --env-id StackCube-v0 --demo-path data/StackCube/trajectory.h5 --control-mode pd_ee_delta_pos \
      --scores "$S/stack_scores.npz" --init-ckpt "$d/checkpoints/$tag.pt" --err-out "$S/stack_err_${run}_${tag}.npz" --exp-name err > "${L}_${run}_${tag}.log" 2>&1
    echo "$run $tag: $(grep -E '^ERR n' "${L}_${run}_${tag}.log" | cut -c1-120)"
    echo "$run $tag: $(grep -E 'ERR_VS_CRIT|Traceback|Error' "${L}_${run}_${tag}.log" | tail -1 | cut -c1-160)"
  done
done
