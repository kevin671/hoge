# Source this at the top of every job: `source "$REPO/agent/env.sh"`.
export WORK="${WORK:-/workspace/pil}"
export RR="$WORK/rr"
export DATA_DIR_PROCESSED="$WORK/data"
export DATA_DIR_RAW="$WORK/data_raw"
export CKPT="$WORK/ckpt"
export RUNS="$WORK/runs"
export WANDB_MODE=disabled
export WANDB_SILENT=true
export HYDRA_FULL_ERROR=1
export PYTHONUNBUFFERED=1
mkdir -p "$DATA_DIR_PROCESSED" "$CKPT" "$RUNS"
if [ -f "$WORK/miniforge3/etc/profile.d/conda.sh" ]; then
  source "$WORK/miniforge3/etc/profile.d/conda.sh"
  conda activate "$WORK/env" 2>/dev/null
  export LD_LIBRARY_PATH="$WORK/env/lib:${LD_LIBRARY_PATH:-}"
fi
for f in /usr/share/vulkan/icd.d/nvidia_icd.json /etc/vulkan/icd.d/nvidia_icd.json; do [ -f "$f" ] && export VK_ICD_FILENAMES="$f"; done
export PYTHONPATH="$REPO:$RR:${PYTHONPATH:-}"
# Isaac Gym's plugin loader fails intermittently on the network filesystem (see ops/N007).
# The operator keeps the plugin directory on local disk behind a symlink; restore it if the
# container was reset and the local copy is gone.
_B="$WORK/isaacgym/python/isaacgym/_bindings"
if [ -L "$_B/linux-x86_64" ] && [ ! -e "$_B/linux-x86_64" ] && [ -d "$_B/linux-x86_64.mfs" ]; then
  mkdir -p /opt/isaacgym_bindings && cp -a "$_B/linux-x86_64.mfs" /opt/isaacgym_bindings/linux-x86_64
fi
