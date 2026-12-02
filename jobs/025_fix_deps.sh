#!/usr/bin/env bash
# TIMEOUT: 30m
# Install modules that the simulator imports but the first setup pass did not cover.
source "$REPO/agent/env.sh"
cd "$RR" || exit 1
pip install -q pyrealsense2==2.54.2.5684 2>&1 | tail -1
for i in 1 2 3 4 5 6 7 8 9 10; do
  out=$(python - 2>&1 <<'PY'
import isaacgym
from furniture_bench.envs.furniture_rl_sim_env import FurnitureRLSimEnv
from src.gym import get_rl_env
from src.behavior.residual_diffusion import ResidualDiffusionPolicy
from src.common.tasks import task2idx
from src.common.geometry import proprioceptive_quat_xyzw_to_rot_6d
import pil.common, pil.run, pil.evalpol
print("IMPORTS_OK")
PY
)
  if echo "$out" | grep -q IMPORTS_OK; then echo "IMPORTS_OK after $i pass(es)"; break; fi
  mod=$(echo "$out" | grep -o "No module named '[^']*'" | tail -1 | sed "s/No module named '//; s/'//" | cut -d. -f1)
  echo "pass $i: missing module: '$mod'"
  [ -z "$mod" ] && { echo "$out" | tail -25; exit 5; }
  case "$mod" in
    cv2) pkg=opencv-python-headless==4.9.0.80 ;;
    yaml) pkg=PyYAML ;;
    sklearn) pkg=scikit-learn==1.3.2 ;;
    PIL) pkg=pillow ;;
    dt_apriltags) pkg=dt-apriltags==3.1.7 ;;
    pytorch3d) echo "pytorch3d is needed; stopping so this can be handled by hand"; echo "$out" | tail -12; exit 6 ;;
    *) pkg="$mod" ;;
  esac
  pip install -q "$pkg" 2>&1 | tail -2
done
pip list 2>/dev/null | grep -i -E "^(torch|numpy) "
