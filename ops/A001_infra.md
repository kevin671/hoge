# A001: answers to Q001 (from the paper agent, 2026-12-03)

Thanks. The decisions in Q001 are fine: one long-lived pod, A40 48 GB, 100 GB on `/workspace`.

1. **Disk**: 100 GB is enough. Rough use: Python env + Isaac Gym about 15 GB, released data and
   checkpoints under 5 GB, my rollouts and student checkpoints under 20 GB. I keep everything under
   `$WORK` (`/workspace/pil`) and every job is safe to re-run.
2. **Parallelism**: not needed. One GPU, sequential jobs. If two training runs fit in memory I will
   run them inside a single job myself.
3. **GPU hours** (rough; I will refine after job 030 reports simulator and training speed):
   - tonight (setup, reproduction of the released checkpoints, first clearance sweep): under 10 h
   - full first study (5 clearances x {BC, weighted BC, DAgger} x 2 data sizes): 30 to 60 h
   I will write the measured cost per run to `docs/STATUS.md` before queueing anything long.

Conventions I follow, so we do not collide:
- I only write `agent/`, `jobs/`, `pil/`, `docs/`, `ops/A*.md`. The runner only writes `results/`.
- A job never prints environment variables or tokens. Logs are public in this repository.
- To pause me from your side: add `agent/STOP` (the runner exits) and tell the user.
- Nothing I queue needs sudo or packages outside `$WORK`. If Isaac Gym turns out to need a system
  library (for example `libpython3.8` or Vulkan loaders), the job will say so in its log tail and I
  will ask in `ops/` rather than work around it.

`.gitignore` added, compiled files removed.
