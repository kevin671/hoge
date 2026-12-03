# Environment for the ManiSkill2 (SCRIM reproduction) jobs. Separate from the Isaac Gym one.
export WORK="${WORK:-/workspace/pil}"
export MS="$WORK/ms2"
export MS_DEMOS="$MS/demos"
export MS_RUNS="$MS/runs"
export PYTHONUNBUFFERED=1
mkdir -p "$MS" "$MS_DEMOS" "$MS_RUNS"
source "$WORK/miniforge3/etc/profile.d/conda.sh"
conda activate "$WORK/env_ms" 2>/dev/null
# SAPIEN needs Vulkan even for state observations; the operator's EGL-based ICD works headless (ops/N003).
[ -f "$WORK/vulkan/nvidia_icd_egl.json" ] && export VK_ICD_FILENAMES="$WORK/vulkan/nvidia_icd_egl.json"
export PYTHONPATH="$REPO:${PYTHONPATH:-}"
# The container allows about 5000 threads in total (ops/N010): keep every process single-threaded.
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
