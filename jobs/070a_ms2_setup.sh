#!/usr/bin/env bash
# TIMEOUT: 120m
# SCRIM reproduction, step 1: ManiSkill2 environment, official demonstrations for StackCube and
# PegInsertionSide, converted to state observations with end-effector delta-pose control.
set -x
export WORK="${WORK:-/workspace/pil}"
source "$WORK/miniforge3/etc/profile.d/conda.sh"
[ -d "$WORK/env_ms" ] || conda create -y -q -p "$WORK/env_ms" python=3.9 > /dev/null || exit 11
set +x; source "$REPO/agent/env_ms.sh"; set -x
python --version
pip install -q "pip<24.1" "setuptools<70"
pip install -q torch==2.3.0 --index-url https://download.pytorch.org/whl/cu121 || exit 12
pip install -q "mani_skill2==0.5.3" "numpy<2" h5py tqdm gdown huggingface_hub 2>&1 | tail -3
pip list 2>/dev/null | grep -i -E "^(mani|sapien|gymnasium|numpy|torch|h5py) "
set +x
echo "== VK_ICD_FILENAMES is $([ -n "$VK_ICD_FILENAMES" ] && echo set || echo NOT set)"
python - <<'PY' 2>&1 | tail -40
import traceback
try:
    import gymnasium as gym, numpy as np, mani_skill2.envs
    for name in ["StackCube-v0", "PegInsertionSide-v0"]:
        for cm in ["pd_ee_delta_pose", "pd_ee_delta_pos"]:
            try:
                env = gym.make(name, obs_mode="state", control_mode=cm)
                o, _ = env.reset(seed=0)
                a = env.action_space.sample(); o2, r, term, trunc, info = env.step(a)
                print("OK", name, cm, "obs", o.shape, "act", env.action_space.shape, "low/high", env.action_space.low[:3], env.action_space.high[:3], "max_steps", env.spec.max_episode_steps, "info", {k: (v if np.isscalar(v) or isinstance(v, (bool, np.bool_)) else "..") for k, v in info.items()})
                env.close()
            except Exception:
                traceback.print_exc(limit=4); print("FAIL", name, cm)
except Exception:
    traceback.print_exc(limit=6)
PY
cd "$MS_DEMOS" || exit 1
for t in StackCube-v0 PegInsertionSide-v0; do
  [ -f "v0/rigid_body/$t/trajectory.h5" ] || python -m mani_skill2.utils.download_demo "$t" -o "$MS_DEMOS" 2>&1 | tail -3
  ls -la "v0/rigid_body/$t/" 2>&1 | head
  out="v0/rigid_body/$t/trajectory.state.pd_ee_delta_pose.h5"
  if [ ! -f "$out" ]; then
    python -m mani_skill2.trajectory.replay_trajectory --traj-path "v0/rigid_body/$t/trajectory.h5" --save-traj \
      --target-control-mode pd_ee_delta_pose --obs-mode state --num-procs 32 > "$WORK/logs/ms2_replay_$t.log" 2>&1
    echo "replay exit $?"; tr '\r' '\n' < "$WORK/logs/ms2_replay_$t.log" | grep -v "^\s*$" | tail -6 | cut -c1-300
  fi
  ls -la "v0/rigid_body/$t/" | head
  python - "$out" <<'PY' 2>&1 | tail -12
import sys, h5py, json, numpy as np
p = sys.argv[1]
try:
    f = h5py.File(p, "r"); ks = list(f.keys()); print("episodes in file:", len(ks))
    g = f[ks[0]]; print("keys:", list(g.keys())); print("obs", g["obs"].shape, "actions", g["actions"].shape, "success" in g and g["success"][-3:])
    L = [f[k]["actions"].shape[0] for k in ks]; print("episode length mean/min/max:", np.mean(L), min(L), max(L))
    A = np.concatenate([f[k]["actions"][:] for k in ks[:50]]); print("action abs p50/p99 per dim:", np.percentile(np.abs(A), 50, axis=0).round(3), np.percentile(np.abs(A), 99, axis=0).round(3))
    j = json.load(open(p.replace(".h5", ".json"))); print("json env_info:", j.get("env_info")); print("first episode meta:", {k: v for k, v in j["episodes"][0].items() if k != "reset_kwargs"})
    print("n episodes with success in json:", sum(1 for e in j["episodes"] if e.get("info", {}).get("success", False)), "of", len(j["episodes"]))
except Exception as e:
    import traceback; traceback.print_exc(limit=3)
PY
done
df -h "$WORK" | tail -1
echo MS2_SETUP_DONE
