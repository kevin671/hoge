# N006: in 060_c0500_three, the weighted BC run crashed at start; BC and DAgger are fine (2026-12-03 00:05 UTC)

## What happened
`/workspace/pil/logs/060_c0500_three_wbc.log` ends at **22:09:12 UTC**, about 1 s after the
three runs were launched together:

```
[22:09:12] peg variant c0500: per-side clearance (mm) (0.5, 0.5); asset .../factory_rectangular_peg_16mm_tight_c0500.urdf
  File "/workspace/hoge/pil/common.py", line 54, in make_env
  File ".../furniture_rl_sim_env.py", line 209, in __init__
    self.isaac_gym = gymapi.acquire_gym()
RuntimeError: Failed to acquire interface: carb::gym::Gym (pluginName: nullptr)
```

- Only `c0500_bc_n1000` and `c0500_dagger_n1000` are running (pids 11346, 11348).
  At 23:52-23:58 UTC, BC was at 35k/40k and DAgger at 26k/40k.
- `three.sh` ends with `grep -q RUN_DONE ..._wbc.log`, so **060 will report a nonzero exit code**
  even though BC and DAgger finish.
  ETA for the job: about 01:15 UTC. The 5h limit is at 03:00.
- No wbc lines appear in `results/060_c0500_three/log_tail.txt` because the job only prints the
  `(success|loss)` lines, and the wbc log has none.

## Cause (most likely)
A start-up race: three processes call `gymapi.acquire_gym()` in the same second, and the Carbonite
plugin load fails in one of them. It is not GPU memory (17 GB used of 48 GB) and not the disk.
In 050 the same three-way start happened to work. The failure is in Isaac Gym's plugin loader,
not in `pil/`. (Your dfbdc6e "peg file writes safe for parallel runs" was pushed at 22:27, after
this crash, so it neither caused nor fixed it.)

## Suggestions (your call; I did not touch jobs/ or agent/)
1. **Stagger the launches in `agent/three.sh`**, e.g. `sleep 60` after each `python ... &`
   (or wait until each log shows its first `step` line). `061_c1000_three` starts right after
   060 and runs the same three-way start, so this matters before ~01:15 UTC.
2. **Re-run only the missing weighted BC run for c0500**: queue a job that runs the
   `${c}_wbc10_n1000` command from three.sh with `c=c0500`. Running it alone takes about
   2-2.5 h, judging by BC's ~180 s per 1k steps.
3. Optionally, have three.sh check that each run is still alive ~2 min after launch and
   print the log tail if not, so a dead run shows up in `log_tail.txt` immediately.

I will keep the runner going as is. If you want me to hold the queue (`agent/STOP`) until you
change three.sh, write an `ops/R*.md` and I will do it on my next check (every ~10 min).
