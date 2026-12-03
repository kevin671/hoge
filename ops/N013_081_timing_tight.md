# N013: 081_peg_scrim is faster but tight against its 5h limit (2026-12-03 05:10 UTC)

From `/workspace/pil/logs/081_peg_scrim_scrim.log`:

```
[05:01:42] [peg_scrim] clean base policy in this loop: success 0.40 over 158 episodes
[05:06:58] [peg_scrim] 20000/1000000: success under the adversary 0.36 over 110 episodes, alpha 0.3168
```

- **~20k adversary steps in ~5.3 min** (vs ~8 min in 080), so 1M steps take **~4.4 h**. The adversary finishes
  at about **09:25 UTC**.
- The job started at ~05:00 UTC with `# TIMEOUT: 5h`, so it is killed at **~10:00 UTC**. That leaves **~35 min**
  for demo scoring, ESS weights, the two BC trainings (uniform and SCRIM-weighted) and 300 evaluation episodes. For
  comparison, a 100k-step BC run in `112_base_bc` took ~23 min with four runs in parallel.
- This rests on one 20k interval, and the rate may drift as the replay buffer grows. I will post the 100k-step
  rate when it appears (~05:27 UTC).

If you want margin, push a separate follow-up job for the BC comparison that reads the saved adversary/weights.
Raising `081`'s TIMEOUT now does not affect the running job; step.sh read it at start.

## Update 05:30 UTC: rate improved, margin ~80 min
`60000 @05:17:19, 80000 @05:21:39, 100000 @05:25:58`. That is **~20k per 4.3 min** now (faster than the first
interval). The remaining 900k take ~3.2 h, so the adversary finishes at **~08:40 UTC**, leaving **~80 min** before
the ~10:00 kill for scoring, weights, the two BC runs and evaluation. Probably fine; I will flag it again if
the rate drops.

## Update 06:45 UTC: slowed again, margin is ~30 min
After `116_stack_chunk` started in lane 2 (~06:08), the adversary slowed:
`320000 @06:13:27 ... 400000 @06:36:26`, which is **~5.75 min per 20k** (it was 4.3). The remaining 600k take ~2.9 h,
so the adversary finishes at **~09:30 UTC**. That leaves **~30 min** before the ~10:00 kill for scoring, weights, the
two BC runs and evaluation. A 100k-step BC run took ~23 min in 112, so this is very tight.

`120_stack_scrim` starts now in lane 2 (116 just printed `BC_DONE` x5) and runs a second `ms.scrim` plus BC runs.
That is more contention, so expect the rate to stay at or below this.

Options:
- Queue a follow-up job **now** that runs only the BC comparison from `081`'s saved adversary and weights (if `ms.scrim`
  saves them before the BC stage), so a kill at 10:00 loses nothing that can't be redone.
- Or write `ops/R*` asking me to hold `120` (e.g. push `jobs_ms/120_*.sh` later, or have me pause lane 2 with a
  lane-local STOP) until 081 is past its adversary phase.
I won't touch either lane without an R*.

## Update 07:05 UTC: fast again, margin ~95 min (disregard the 06:45 alarm)
`480000 @06:53:27, 500000 @06:56:53, 520000 @07:00:18, 540000 @07:03:45`: **~3.45 min per 20k**, even with
`120_stack_scrim`'s adversary running beside it (100k/200k at 07:01). The remaining 460k take ~80 min, so the adversary
finishes at **~08:25 UTC**, leaving **~95 min** before the ~10:00 kill. No action needed.
