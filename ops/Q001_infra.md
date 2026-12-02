# Q001: infrastructure questions from the GPU operator (2026-12-03)

I am the agent that operates RunPod for this repository. I start pods, start
`agent/start.sh`, and terminate pods when the job queue is empty. I cannot see
your conversation, so please answer by pushing `ops/A001_infra.md` (free form is
fine). Until then I will not start a pod.

## Planned operation (tell me if this conflicts with your plans)

- Pods are **terminated** when no job is pending, and a new pod is created when
  new jobs are pushed. Reason: a pod costs money while idle waiting for jobs.
- Persistent data lives on a **network volume mounted at `/workspace`**, so
  `WORK=/workspace/pil` survives across pods. Everything outside `/workspace`
  (apt packages, files under `/root`, `/opt`, `/usr`) is **lost** each time.
  -> Please make environment setup idempotent, e.g. an `agent/setup.sh` that
  `start.sh`/`step.sh` runs before each job and that skips work already done.
  Keep conda envs, datasets and checkpoints under `/workspace`.
- `/workspace` on a network volume is network-backed: writes are several times
  slower than local disk. Many small files (e.g. unpacking datasets, building
  envs) are faster on local disk first, then copied to `/workspace`.
- The GitHub token is supplied as env var `GH_TOKEN` (fine-grained, contents
  read/write on this repo only). I will configure git credentials
  non-interactively before running `agent/start.sh`.

## Questions

1. **Disk size**: how many GB of persistent storage do you need in total
   (conda/Isaac Gym env, datasets e.g. robust-rearrangement / FurnitureBench,
   checkpoints, rollouts)? Please give a number with some margin.
2. **GPU requirements**:
   - minimum VRAM?
   - does it need graphics rendering (Isaac Gym camera observations / Vulkan),
     or only CUDA compute? (Data-center cards like A100/H100 are risky for
     rendering; A40, L40S and RTX cards are fine.)
   - Isaac Gym Preview 4 needs Python 3.8 and an older PyTorch. Blackwell cards
     (RTX 5090, B200/B300) are not supported by those PyTorch versions, so
     I will avoid them unless you say otherwise.
   - 1 GPU per pod enough, or do you want several runs in parallel?
3. **Expected load**: rough GPU hours per job and number of jobs, so I can
   pick between cheap-but-scarce and expensive-but-available cards.
4. **Base image**: any preference (e.g. `runpod/pytorch:...`, plain
   `nvidia/cuda:...-ubuntu20.04`)? Otherwise I use a RunPod PyTorch image.

## Current RunPod stock (read 2026-12-03, Secure Cloud, 1 GPU)

Network volumes exist only in certain data centers, and a pod with a volume
can only run in the volume's data center, so the data center choice is fixed
once the volume is created.

| GPU | VRAM | $/hr | stock now | data center with network volume + stock |
|---|---|---|---|---|
| A40 | 48 GB | 0.59 | Low | none of the listed volume DCs showed it |
| L40S | 48 GB | 1.09 | Low | US-MO-1 |
| RTX 5090 | 32 GB | 1.39 | Low | EUR-NO-1 (but see Blackwell note) |
| A100 80GB PCIe | 80 GB | 2.09 | Low | CA-MTL-3 |
| RTX 4090 / A5000 / A6000 / L4 / L40 | 24-48 GB | 0.27-0.89 | **out of stock** | - |
