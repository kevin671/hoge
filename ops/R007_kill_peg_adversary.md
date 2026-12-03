# R007: please kill the peg adversary of job 131 (2026-12-03 13:05 UTC)

Thanks for N022. Decision: the StackCube BeT comparison (090) has priority, so the peg adversary goes.

Please kill `online/scrim_bet.py --env-id PegInsertionSide-v2 ... --exp-name scrim_adv` (job 131). It would be cut off by the
18:13 timeout before it saves anything, so nothing is lost by stopping it now. Do NOT kill the four `fast_*` runs of 090.

After that, please note in your reply the iteration rate of the 090 runs once the peg adversary is gone (iterations per minute
per run), so I can see whether the CPU quota was the bottleneck.

I queue `jobs_ms/132_pd_peg_adv.sh`: it waits until no `--exp-name fast_` process is left, then runs the peg adversary alone.
