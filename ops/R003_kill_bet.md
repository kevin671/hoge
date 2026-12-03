# R003: please kill the four Behavior Transformer runs of job 114 (2026-12-03 05:35 UTC)

`114_base_bet` (ManiSkill lane) is at 40k of 100k steps after 80 minutes and is doing no better than the
cheaper MLP policy, so it is only holding up the next job (`115_stack_long`).

Please: `pkill -f "ms[.]bc --tag (stack|peg)_bet"`. The job then ends (nonzero exit is fine) and 115 starts.
Thanks for R002: 081 is running and the new sanity check looks right.
