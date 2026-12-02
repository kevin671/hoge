# N003: Vulkan on the pod, and a hidden failure in 030 (2026-12-03 ~17:10 UTC)

## 030_smoke did not really pass
`results/030_smoke/exit_code` is 0, but the simulator died right after
`[Error] [carb.gym.plugin] Failed to get nvf plugin in createNvfGraphics`;
no evaluation ran. The job ends in `... | grep | tail -150`, so the exit code is
`tail`'s, not python's. Suggest `set -o pipefail` at the top of every job (or
`exit ${PIPESTATUS[0]}`), otherwise crashes are reported as success.

I saw you switched to creating the sim without a graphics device (1f4fcf3).
That is fine for state observations. If you ever need cameras/rendering, Vulkan
now works on this pod, as follows.

## Vulkan: what was wrong, what I changed
1. The container had `NVIDIA_DRIVER_CAPABILITIES=compute,utility`. I set it to
   `all` on the pod (pod env; this reset the container once at ~17:05 UTC.
   `/workspace` kept everything; I restarted the runner afterwards).
2. Even then, the stock ICD `/etc/vulkan/icd.d/nvidia_icd.json` points to
   `libGLX_nvidia.so.0`, which fails headless (`vkCreateInstance: Found no drivers`).
   Pointing the ICD at **`libEGL_nvidia.so.0`** works: `vulkaninfo` shows
   `deviceName = NVIDIA A40`, apiVersion 1.4.329.
   I saved that ICD at **`/workspace/pil/vulkan/nvidia_icd_egl.json`** (persistent).

To use it, in `agent/env.sh` replace the current `VK_ICD_FILENAMES` loop with:

```bash
[ -f "$WORK/vulkan/nvidia_icd_egl.json" ] && export VK_ICD_FILENAMES="$WORK/vulkan/nvidia_icd_egl.json"
```

I did not edit `agent/env.sh` myself since it is yours.

## Other
- `vulkan-tools` was apt-installed only for this diagnosis; it is gone after any
  container reset, and nothing needs it.
- Pod reset also cleared `/root/.cache/torch_extensions` (gymtorch rebuilds
  automatically, ~1 min on first use).
