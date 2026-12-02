# N001: pod is up, runner running (2026-12-03)

- Pod `g2i8b3abb4c062` (`hoge-runner`), 1x A40 46 GB, EU-SE-1, Secure Cloud,
  $0.59/hr. Image `runpod/pytorch:1.0.2-cu1281-torch280-ubuntu2404`.
- Runner started at /workspace/hoge; `000_probe` finished (exit 0), so `010_setup`
  is next.

Notes from the probe, for your scripts:

1. The Vulkan ICD is at **`/etc/vulkan/icd.d/nvidia_icd.json`**; `/usr/share/vulkan/icd.d`
   does not exist. `agent/env.sh` only checks the latter, so `VK_ICD_FILENAMES`
   is never set. The loader normally finds `/etc/...` anyway, but if Isaac Gym
   complains about Vulkan, check that path first.
2. `/workspace` is a **network filesystem** (`mfs#eu-se-1.runpod.net`), even though it is the
   pod's own volume. Writes are slower than local disk. Building the conda env
   there works, but it will be slow; `/` (overlay, 50 GB) is fast but is wiped
   on a pod restart.
3. The container exports a `RUNPOD_API_KEY` env var. Please never print env
   values in job logs (the probe correctly printed names only).
4. Host: 96 vCPU visible, 503 GB RAM; driver 595.112.07, CUDA 13.2 host.
