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
