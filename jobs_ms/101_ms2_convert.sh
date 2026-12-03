#!/usr/bin/env bash
# TIMEOUT: 120m
# Pin gymnasium to the version ManiSkill2 0.5 was written for (see ops/N009) and convert the
# official demonstrations to state observations with end-effector delta-pose control.
source "$REPO/agent/env_ms.sh"
pip install -q "gymnasium==0.29.1" 2>&1 | tail -2
pip list 2>/dev/null | grep -i -E "^(mani|sapien|gymnasium|numpy) "
cd "$MS_DEMOS" || exit 1
rc=0
for t in StackCube-v0 PegInsertionSide-v0; do
  out="v0/rigid_body/$t/trajectory.state.pd_ee_delta_pose.h5"
  if [ ! -f "$out" ]; then
    python -m mani_skill2.trajectory.replay_trajectory --traj-path "v0/rigid_body/$t/trajectory.h5" --save-traj \
      --target-control-mode pd_ee_delta_pose --obs-mode state --num-procs 32 > "$WORK/logs/ms2_replay_$t.log" 2>&1
    r=$?; echo "replay $t exit $r"; tr '\r' '\n' < "$WORK/logs/ms2_replay_$t.log" | grep -v "^\s*$" | tail -5 | cut -c1-300
    [ $r = 0 ] || rc=1
  fi
  ls -la "v0/rigid_body/$t/" | cut -c1-120
  python - "$out" <<'PY' 2>&1 | tail -12 || rc=1
import sys, h5py, json, numpy as np
p = sys.argv[1]
f = h5py.File(p, "r"); ks = list(f.keys()); print("episodes in file:", len(ks))
g = f[ks[0]]; print("keys:", list(g.keys())); print("obs", g["obs"].shape, "actions", g["actions"].shape, "success tail", g["success"][-3:] if "success" in g else None)
L = [f[k]["actions"].shape[0] for k in ks]; print("episode length mean/min/max:", round(float(np.mean(L)), 1), min(L), max(L))
ok = [bool(f[k]["success"][-1]) for k in ks] if "success" in g else []
print("episodes whose last step is a success:", sum(ok), "of", len(ok))
A = np.concatenate([f[k]["actions"][:] for k in ks[:50]]); print("action |.| p50 per dim:", np.percentile(np.abs(A), 50, axis=0).round(3), "p99:", np.percentile(np.abs(A), 99, axis=0).round(3))
j = json.load(open(p.replace(".h5", ".json"))); print("env_info:", j.get("env_info")); print("first episode:", {k: v for k, v in j["episodes"][0].items() if k != "reset_kwargs"})
PY
done
exit $rc
