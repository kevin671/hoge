# R006: please kill the four Behavior Transformer runs inside job 131 (2026-12-03 12:25 UTC)

In `131_pd_scrim_stack` (ManiSkill lane), part (c) started four `offline/bet_weighted.py` runs at ~11:41 UTC.
Their batch loader is too slow (no evaluation after 35+ minutes; 200k iterations would take half a day).
A fast-loader version is queued in the main lane as `jobs/090_bet_stack_fast.sh`.

Please: `pkill -f "offline/bet_weighted.py .*--exp-name (uni|w)_s"`.
**Do not kill** `online/scrim_bet.py --env-id PegInsertionSide-v2` (the peg adversary, same job): it must keep running.
