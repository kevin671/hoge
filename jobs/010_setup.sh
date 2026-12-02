#!/usr/bin/env bash
# TIMEOUT: 90m
# Build the Python 3.8 environment: Isaac Gym, the ResiP code and its simulator fork.
set -x
export WORK="${WORK:-/workspace/pil}"; mkdir -p "$WORK"; cd "$WORK" || exit 1
S3=https://iai-robust-rearrangement.s3.us-east-2.amazonaws.com

if [ ! -x "$WORK/miniforge3/bin/conda" ]; then
  wget -q https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-Linux-x86_64.sh -O mf.sh || exit 11
  bash mf.sh -b -u -p "$WORK/miniforge3" > /dev/null || exit 12
  rm -f mf.sh
fi
source "$WORK/miniforge3/etc/profile.d/conda.sh"
[ -d "$WORK/env" ] || conda create -y -q -p "$WORK/env" python=3.8 > /dev/null || exit 13
conda activate "$WORK/env" || exit 14
python --version
pip install -q "pip==23.3.2" "setuptools==65.5.0" "wheel==0.38.4"

pip install -q torch==2.3.0 torchvision==0.18.0 --index-url https://download.pytorch.org/whl/cu121 || exit 20

if [ ! -d "$WORK/isaacgym" ]; then
  wget -q "$S3/packages/IsaacGym_Preview_4_Package.tar.gz" -O ig.tgz || exit 30
  tar -xzf ig.tgz && rm -f ig.tgz
fi
pip install -q -e "$WORK/isaacgym/python" || exit 31

[ -d "$WORK/rr" ] || git clone -q https://github.com/ankile/robust-rearrangement.git "$WORK/rr" || exit 40
cd "$WORK/rr"
if [ ! -f furniture-bench/setup.py ]; then
  rm -rf furniture-bench
  git clone -q https://github.com/ankile/furniture-bench.git furniture-bench || exit 41
  git -C furniture-bench checkout -q 52e7c686a16b10615539ec480694ef95f69dfe43 || echo "WARN: pinned simulator commit not found, using default branch"
fi
git rev-parse HEAD; git -C furniture-bench rev-parse HEAD

pip install -q numpy==1.24.4 scipy==1.10.1 "gym==0.22.0" gymnasium==0.28.1 \
  diffusers==0.26.3 huggingface-hub==0.20.3 transformers==4.38.1 timm==0.9.16 einops==0.8.0 \
  hydra-core==1.3.2 omegaconf==2.3.0 zarr==2.16.1 numcodecs==0.12.1 tensordict==0.4.0 \
  wandb==0.16.3 wandb_osh==1.2.2 ipdb tqdm boto3 rich joblib numba==0.58.1 \
  opencv-python-headless==4.9.0.80 trimesh==4.3.2 imageio==2.31.3 imageio-ffmpeg moviepy==1.0.3 \
  matplotlib==3.7.5 pandas h5py tyro==0.5.10 termcolor scikit-learn==1.3.2 dt-apriltags==3.1.7 \
  protobuf==3.20.0 2>&1 | tail -5
pip install -q --no-deps -e furniture-bench || exit 42
pip install -q --no-deps -e . || exit 43
pip install -q torch==2.3.0 torchvision==0.18.0 numpy==1.24.4 --index-url https://download.pytorch.org/whl/cu121 --extra-index-url https://pypi.org/simple 2>&1 | tail -2

set +x
export LD_LIBRARY_PATH="$WORK/env/lib:${LD_LIBRARY_PATH:-}"
echo "== import checks (each line: OK or the error)"
chk() { python - <<PY 2>&1 | tail -4
try:
    $1
    print("OK   $1")
except Exception as e:
    import traceback; traceback.print_exc(limit=3); print("FAIL $1")
PY
}
chk "import isaacgym"
chk "import isaacgym, torch; print(torch.__version__, torch.cuda.is_available(), torch.cuda.get_device_name(0))"
chk "import isaacgym, furniture_bench"
chk "import isaacgym; from furniture_bench.envs.furniture_rl_sim_env import FurnitureRLSimEnv"
chk "import isaacgym; from src.behavior import get_actor"
chk "import isaacgym; from src.behavior.residual_diffusion import ResidualDiffusionPolicy"
chk "import isaacgym; from src.gym import get_rl_env"
chk "import isaacgym; from src.dataset.normalizer import LinearNormalizer"
pip list 2>/dev/null | grep -i -E "^(torch|numpy|gym|gymnasium|diffusers|isaacgym|zarr|wandb|tensordict|pytorch3d) " 
df -h "$WORK" | tail -1
echo SETUP_DONE
