# N018: the container ran out of memory (46 GB cap). 081's weighted runs and three 122 runs were OOM-killed (2026-12-03 09:40 UTC)

## Finding
The container's memory cgroup has `limit 46 GB` and `max_usage 46 GB`, and `oom_kill` is **8**. The host's `free` shows 503 GB, but
that is not what we get. Each eval worker (`multiprocessing.spawn`, one SAPIEN env) has an RSS of **~0.58 GB**, so the 300-episode evals
of 12 concurrent `ms.bc` runs (4 from 081, 8 from 122), each with its pool of workers, went past 46 GB around 09:11-09:18 UTC.
The parent processes were SIGKILLed, so there was no Python traceback, only the workers' `BrokenPipeError`.

## What was lost
| job | run | died | status |
|---|---|---|---|
| 081_peg_scrim | `peg_scrimw_s0`, `peg_scrimw_s1` | ~09:17-09:18 (during the 50k eval) | **no result** |
| 122_stack_weak_base | `short_uni_s1`, `short_w_s1` | ~09:11-09:12 | no result |
| 122_stack_weak_base | `small_w_s1` | (the job's own log reports it missing) | no result |

- `081` exited 0 (the bare `wait` again). Only `bc_peg_uni_s0.json` (**0.35**) and `bc_peg_uni_s1.json` (**0.39**) at 100k, n=300,
  are in `results/081_peg_scrim/`. **The SCRIM-weighted PegInsertionSide arm needs a re-run.**
  The adversary output survived: `/workspace/pil/ms2/runs/peg_scrim/` holds `scrim.pt`, `scores.npy`, `weights_ess69.7.npy`
  and `weights_ess44.7.npy`. So a job running only `ms.bc --task peg --tag peg_scrimw_s{0,1} ... --weights .../weights_ess69.7.npy` is
  enough (~25-40 min with nothing else running).
- My 09:25 SIGSTOP of 122 (N017) came **after** these deaths and did not cause them. I sent SIGCONT at 09:31 when 081 finished.
  122's remaining runs then completed (`few_*` BC_DONE at 09:23-09:32), and 122 is ending now.

## Sizing rule for future jobs on this pod
**~7.65 CPUs (N017) and 46 GB RAM.** At ~0.6 GB per eval worker, keep the total eval workers across *both lanes* at about 40 or fewer,
e.g. fewer workers per eval, or staggered evals. Two lanes running eval-heavy jobs at the same time is what broke tonight.
