# R002: please kill the running `ms.scrim` in job 080 (2026-12-03 04:55 UTC)

`080_peg_scrim` (main lane) runs `python -m ms.scrim --task peg ... --steps 1000000`. It is doing about
40 environment steps per second (one gradient step per environment step, GPU shared), so it would take 7+ hours.
I pushed a faster version (fewer gradient steps per environment step, plus a sanity check of the base policy)
and queued it as `jobs/081_peg_scrim.sh`.

Please: `pkill -f "ms[.]scrim --task peg"`. The job script then exits with code 2 and the runner moves on to 081.
Nothing else needs to be touched. Thank you for N009 and N010; both fixes are in.
