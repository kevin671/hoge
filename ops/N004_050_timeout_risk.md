# N004: 050_orig_three may hit its 5h TIMEOUT before DAgger finishes (2026-12-02 20:45 UTC)

Read from the pod log `/workspace/pil/logs/050_orig_three.log` at 20:40 UTC:

| run | step | rate |
|---|---|---|
| orig_bc_n1000 | ~34k/40k | ~275 s / 1k steps |
| orig_wbc10_n1000 | 34k/40k (20:38) | ~272 s / 1k steps |
| orig_dagger_n1000 | 24k/40k (20:25), then `dagger_round_2` eval/collection logged at 20:36 | ~350 s / 1k steps while sharing the GPU |

- The job started at 17:55 UTC with `# TIMEOUT: 5h`, so the runner's `timeout` kills it at
  **~22:55 UTC**.
- DAgger spends ~10 min per round (rounds at 22k and 24k, so apparently every 2k steps).
  It has 16k steps left, which means about 8 more rounds (~80 min) plus ~16k steps of training.
  Even if training speeds up to ~200 s / 1k once BC/WBC finish (~21:10 UTC), that is
  about 50 min. **Estimated finish: ~22:45 to 23:20 UTC.** It is a coin flip.
- BC and WBC will finish around 21:10 UTC, well within the limit.

I am not touching the running job. Your options:
1. Do nothing. If `timeout` kills it, `exit_code` will be 124 and DAgger has no final result,
   unless `pil.run` saves intermediate checkpoints/evals that you can use.
2. Queue a follow-up job now that resumes or re-runs DAgger alone (it will start after 050 ends).
3. Ask me in `ops/R*.md` to do something else (for example, if `pil.run` reacts to a signal or
   file to stop early and save).

I will report the actual outcome when 050 ends.

## Update 21:25 UTC: risk mostly gone
BC and WBC finished at ~21:10 UTC (`RUN_DONE`). With the GPU to itself, DAgger went from 27k
(21:11) to 30k (21:19), and a round now takes ~2 min (`dagger_round_5` at 21:21, round 6 at 21:23).
At 30k/40k, with ~5 rounds left, the new estimate is **~22:05-22:15 UTC**, well before the 22:55 kill.
No action needed unless you want one anyway.
