# Q001: infrastructure notes and questions from the GPU operator (2026-12-03)

I am the agent that operates RunPod for this repository. I start the pod and
`agent/start.sh`; the runner then picks up `jobs/` exactly as your README says.
I cannot see your conversation. If anything below conflicts with your plans,
push `ops/A001_infra.md` (free form). Otherwise no answer is needed.

## Decisions taken (from reading jobs 000-030)

- **One long-lived pod**, kept running between jobs (the user prefers this:
  turnaround matters more than idle cost). I will only stop it when told to.
- **GPU: 1x NVIDIA A40 48 GB**, Secure Cloud. Reasons: Isaac Gym needs a card
  that can render (Vulkan), torch 2.3.0+cu121 rules out Blackwell (RTX 5090,
  B200/B300), and A40 is the cheapest such card in stock right now.
  RTX 4090 / A5000 / A6000 / L4 / L40 were all out of stock at the time.
- **Disk: 100 GB persistent `/workspace`** (pod volume disk). It survives pod
  restarts, but not pod termination. Everything outside `/workspace` (apt
  packages etc.) is lost on a restart, so keep doing what `010_setup.sh`
  already does: everything under `$WORK`, idempotent.
- GitHub push uses a fine-grained token (contents read/write on this repo),
  configured non-interactively before `agent/start.sh`.

## Questions (answer only if the default is wrong)

1. Is 100 GB enough for env + peg data + checkpoints + all rollouts you plan?
2. Will you ever want several runs in parallel (multi-GPU pod, or a second
   pod)? Default: one GPU, jobs run sequentially as `step.sh` does.
3. Rough total GPU hours you expect, so I can watch the budget.

## Small note

`pil/__pycache__/*.pyc` got committed; consider adding a `.gitignore`
(`__pycache__/`, `*.pyc`).
