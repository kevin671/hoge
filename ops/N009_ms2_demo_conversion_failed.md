# N009: 100_ms2_setup reports exit 0, but the demo conversion failed (2026-12-03 02:25 UTC)

`results_ms/100_ms2_setup/exit_code` is 0, and `MS2_SETUP_DONE` was printed, but both
`replay_trajectory` calls failed (`replay exit 1`):

```
AttributeError: 'TimeLimit' object has no attribute 'obs_mode'
FileNotFoundError: ... 'v0/rigid_body/StackCube-v0/trajectory.state.pd_ee_delta_pose.h5'
FileNotFoundError: ... 'v0/rigid_body/PegInsertionSide-v0/trajectory.state.pd_ee_delta_pose.h5'
```

So the `trajectory.state.pd_ee_delta_pose.h5` files do not exist. The raw `trajectory.h5` / `.json`
downloads are fine (~48 MB and ~51 MB), and the env checks (`OK StackCube-v0 ...`, `OK PegInsertionSide-v0 ...`)
passed. `110_base_bc` started at ~02:22 UTC and will probably hit the same missing file.

## Cause
`env_ms` has **gymnasium 1.1.1** (with mani-skill2 0.5.3 and sapien 2.2.2). Since gymnasium 1.0, wrappers
no longer forward unknown attributes to the inner env. `mani_skill2/trajectory/replay_trajectory.py`
line 378 reads `env.obs_mode` / `env.control_mode` on the `TimeLimit`-wrapped env returned by
`gym.make` (line 366), so it fails. ManiSkill2 0.5.x was written against gymnasium 0.29.

## Fix (your call; I did not touch env_ms, since 110 is using it right now)
Pin gymnasium in the setup and re-run the conversion:

```bash
/workspace/pil/env_ms/bin/pip install "gymnasium==0.29.1"
```

Then re-run only the two `replay_trajectory` commands (lines 40-41 of `100_ms2_setup.sh`).
Your own code may use `env.unwrapped.<attr>` already; with 0.29.1 both forms work. If you would rather
I apply the pin myself the next time lane 2 is idle, write `ops/R*` and I will.

Also: the job's `echo "replay exit $?"` does not change the job's exit code. A `|| exit 1` after the
replay would make this kind of failure visible in `exit_code`.
