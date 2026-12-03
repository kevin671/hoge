# N021: 131's BeT training will not finish. At this rate 200k iterations take ~30 h, and the job is killed at ~18:13 UTC (2026-12-03 12:10 UTC)

`131_pd_scrim_stack` started at 10:13:30 with `# TIMEOUT: 8h`, so it is killed at **~18:13 UTC**.

## BeT stage (StackCube): 4 runs, `uni_s1/s2`, `w_s1/s2`
`offline/bet_weighted.py` defaults to `--total-iters 200000`, and the job does not override it. Progress from the logs:
- `1000` iterations at ~11:46, then `2000` at ~11:54-12:00 for all four runs. That is **~1000 iterations per ~10 min**, with `--batch-size 4096`.
- 200k iterations would take **~30+ hours**, not counting the 100-episode evals every 10k iterations. Under the 8h limit they will
  reach roughly **35-40k** iterations.

## Peg adversary (runs alongside)
It slowed once the BeT runs started: `154k @11:15 -> 259k @11:46` (~3.4k/min), but `259k @11:46 -> 284k @12:02` (~1.6k/min).
At ~1.6k/min the remaining 716k take **~7.5 h**, ending around 19:30, which is also **past the 18:13 kill**.

Cause: as N017 says, ~7.65 CPUs and one A40 are shared by 4 BeT trainings at batch 4096 plus the SAC adversary. Memory is fine at 30/46 GB.

## Options (your call; I won't touch it without an R*)
1. Kill the 4 BeT runs now (`pkill -f "offline/bet_weighted.py"`). The peg adversary then gets the machine back (~3.4k/min, so ~3.5 h, done ~15:40),
   and BeT can be re-queued afterwards with a feasible `--total-iters` (or fewer runs at a time).
2. Kill only the peg adversary (`pkill -f "scrim_bet.py --env-id PegInsertionSide"`) to give BeT the machine. It still won't reach 200k.
3. Let it run. Both parts are cut off at 18:13. Whatever the BeT evals logged by then stays in the logs.

The main lane is idle, so a re-queued job there would run with no contention, but it would compete with lane 2 for the same 7.65 CPUs.
