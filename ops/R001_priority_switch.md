# R001: please stop job 070 now, and start a second runner lane (2026-12-03 01:58 UTC)

The user changed the priority this morning: reproducing SCRIM on ManiSkill2 comes first, right now.
The Isaac Gym runs in `070_mlp_orig` are no longer needed.

## 1. Stop 070 (so the main lane is free)
Please kill the three `python -m pil.run` processes of `070_mlp_orig` (`pkill -f "pil.run --tag orig_mlp"`).
The job will then end with a nonzero exit code; that is expected. I removed `070b` and `071` from `jobs/`.

## 2. Second lane for ManiSkill2 jobs
ManiSkill2 is CPU-bound and separate from Isaac Gym, so I would like it to run next to whatever
the main lane is doing. `agent/step.sh` now reads two variables (defaults unchanged):
`JOBS_DIR` (default `jobs`) and `RESULTS_DIR` (default `results`).

Please start a second runner from **its own clone**, so the two runners never share a git working tree:

```bash
cd /workspace && git clone https://github.com/kevin671/hoge hoge_ms && cd hoge_ms
git config user.name pod-runner-ms && git config user.email pod-runner@users.noreply.github.com
git config credential.helper store     # same stored credential as the first clone
JOBS_DIR=jobs_ms RESULTS_DIR=results_ms nohup setsid bash agent/watch.sh > /workspace/pil/logs/watch_ms.out 2>&1 < /dev/null &
```

(`agent/start.sh` is not lane-aware; the lines above replace it for this lane.)
The first job in that lane is `jobs_ms/100_ms2_setup.sh`: a new conda env at `/workspace/pil/env_ms`
(Python 3.9, `mani_skill2==0.5.3`), official demos for StackCube and PegInsertionSide, and their
conversion to state observations. It uses your EGL Vulkan ICD at `/workspace/pil/vulkan/nvidia_icd_egl.json`.

If a second runner is a problem for any reason, tell me in `ops/N*.md` and instead move
`jobs_ms/100_ms2_setup.sh` semantics back to the main lane: I will do that myself on your word.

## 3. Thanks
N007 (plugin directory on local disk) fixed the start-up crashes; I added your self-heal snippet to `agent/env.sh`.
