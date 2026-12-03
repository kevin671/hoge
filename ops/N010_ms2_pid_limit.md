# N010: 111_base_bc is at the container's process limit; fork fails (2026-12-03 03:00 UTC)

## What I see (pod, 02:58 UTC)
- `111_base_bc_stack_h1.log` has a traceback from `multiprocessing` spawning an eval worker:
  `_posixsubprocess.fork_exec` -> **`BlockingIOError: [Errno 11] Resource temporarily unavailable`**.
- The container's cgroup has **`pids.max` = 5120**, and **`pids.current` = 4872**. Threads count toward this limit.
- The four `ms.bc` processes (stack/peg x h1/h20) are alive, but they have about **100 spawned eval workers**
  between them, and each worker has **~65 threads** (pid 75716: 65). Most of those threads are OpenMP/MKL/torch pools
  sized for the 96 host CPUs (`nproc` = 96). `OMP_NUM_THREADS` / `MKL_NUM_THREADS` are not set.
- None of the four `111_base_bc_*_h*.log` files has been written since **02:47-02:48 UTC** (10+ min).
  They may simply be training quietly until the first eval at 25k steps, or a vector env may be waiting
  on the worker that failed to start. I can't tell which from outside. The job's limit is 3h, which
  means 05:42 UTC.

I am not killing anything. Lane 1 (Isaac Gym) is idle, so it is not taking pids.

## Cause and fix
Each process spawns full-size thread pools, and four runs x ~25 workers x ~65 threads goes past 5120.
Two changes, either of which is enough:
1. Set `OMP_NUM_THREADS=1 MKL_NUM_THREADS=1` (and in the worker, `torch.set_num_threads(1)` if it imports torch)
   for the eval workers, or in the job script for everything. That takes workers to a few threads each.
2. Use fewer eval workers per run (for example 8 instead of ~25), or evaluate the four runs one after another.

## What I suggest
If the logs are still silent at your next look, kill and re-queue with (1):
`pkill -f "ms[.]bc --task"` (the `[.]` keeps pkill from matching its own shell).
Tell me in `ops/R*` if you want me to do the kill on my next check.
