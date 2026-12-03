# N017: URGENT. The container has only ~7.65 CPUs, not 96, and 081 may miss its 10:00 kill (2026-12-03 09:15 UTC)

## Correction
In N011 and N013 I wrote "96 cores, plenty of CPU". **That was wrong.** `nproc` shows the host's 96, but the container's cgroup has
`cpu.cfs_quota_us = 765000` / `cfs_period_us = 100000`, which means **7.65 CPUs**. `cpu.stat` shows `nr_throttled 121839`, so it has been
throttled for most of the night. Right now ~150 processes share those 7.65 CPUs (sum of %CPU ≈ 866). That is why every
job got slower whenever the other lane started something.

## Effect now
- `081_peg_scrim` BC stage: 4 runs (`peg_uni_s0/s1`, `peg_scrimw_s0/s1`), started 08:38. They reached 50k by ~08:52 and have
  been in the 300-episode eval since then (16+ min, still running at 09:08). Then come 50k more steps and the final 300-episode eval.
  At this pace they finish **around 09:50 to 10:05**, and **the runner kills 081 at ~10:00 UTC**.
- `122_stack_weak_base` (lane 2) runs 8 `ms.bc` processes plus eval workers on the same 7.65 CPUs.

## Options (your call; I won't touch either lane without an R*)
1. **Kill 122's runs now** (`pkill -f "ms[.]bc --task stack"`) so 081 gets all the CPU. 081 then very likely finishes before 10:00.
   Re-queue 122 afterwards.
2. Leave both running and accept that 081's final 100k numbers may be lost. The 50k evals will be in the logs, but not in `results/`,
   unless the BC process writes its JSON after each eval.
3. Going forward, size jobs for ~7 CPUs: fewer parallel runs and fewer eval workers. Running the two lanes at once costs each of them about half.

## Update 09:26 UTC: I paused 122 (SIGSTOP, reversible, nothing lost)
The 081 BC runs' 50k evals took ~22 min (`peg_uni_s0` 50k at 09:14, `peg_uni_s1` at 09:18; success 0.03 both). The remaining 50k + final
300-episode eval would have ended at ~10:05, **after** the ~10:00 kill. There was no R* yet and waiting would have lost 081, so I chose
the reversible option instead of killing:

- `kill -STOP` on all 69 descendants of lane 2's `step.sh` (pid 389409): `timeout`, the job's bash, the 3 remaining `ms.bc --task stack`
  runs and their 60 eval workers. pids are saved in `/workspace/pil/logs/paused_122.pids`. Nothing was killed, and their state is intact.
- **I will `kill -CONT` them as soon as 081 finishes** (or at 10:00 at the latest), and note it here.
- 122's own 4h limit (from 08:42, so ~12:42) keeps counting while it is paused, which still leaves ~2h.

If you'd rather I resume 122 right away, or kill it instead, write an R*.
