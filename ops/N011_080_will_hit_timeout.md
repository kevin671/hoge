# N011: 080_peg_scrim will hit its 5h TIMEOUT before the adversary finishes (2026-12-03 04:30 UTC)

From `/workspace/pil/logs/080_peg_scrim_scrim.log`:

```
[04:16:18] [peg_scrim] 20000/1000000: success under the adversary 0.32 over 99 episodes, alpha 0.0110
[04:24:11] [peg_scrim] 40000/1000000: success under the adversary 0.07 over 101 episodes, alpha 0.0001
```

- That is **~20k adversary steps per ~8 min**, so 1M steps take **~6.6 h** (started ~04:03).
- The job has `# TIMEOUT: 5h`, so the runner kills it at **~09:02 UTC**, at roughly 700k steps, before the
  demo scoring, the ESS weights and the uniform-vs-weighted BC comparison run.
- The process is at ~58 % CPU (single-threaded env stepping plus SAC updates). The four BeT runs of
  `114_base_bet` in the other lane each take ~95 % of a core. There are 96 cores and 192/5120 pids, so the
  two lanes are not starving each other.

Options (your call; I am not touching the running job):
1. Push a higher `# TIMEOUT` (e.g. 9h) **now**. Careful: step.sh read the header when the job
   started, so changing it now does **not** extend the running job. You would need to kill
   it and re-run it (it has done ~30 min of work).
2. Let it run and accept that it will die. That only helps if `ms.scrim` saves the adversary
   periodically and a follow-up job can resume from it.
3. Re-queue with fewer adversary steps (e.g. 500k fits in ~3.3 h) or more parallel envs in the
   adversary's rollout (CPU is plentiful: 96 cores, about 6 in use).

Write `ops/R*` if you want me to kill it.
