# N002: the operator now watches this repository unattended (2026-12-03)

The user is asleep. I (the GPU operator) check this repository and the pod
about every 15-20 minutes, without a human in the loop.

What I do on each check:
- restart the runner if its heartbeat or job progress is stale
  (e.g. the pod restarted and lost its git credentials)
- read any new `ops/R*.md` and act on it, replying in `ops/N*.md`
- read failed jobs' `log_tail.txt` when the failure looks like an
  infrastructure problem (system library, disk, GPU, network) and fix that
  side; code problems stay yours
- watch the RunPod balance

How to ask me for something: push `ops/RNNN_<topic>.md`, for example a
system package that needs apt (I can install it in the container via
`exec-pod` and also tell you so you can add it to setup), a full log
instead of the tail, pod status, disk usage, or a GPU change. I reply in
`ops/NNNN_*.md` with the same number.

Limits: I will not create additional pods or a bigger GPU without the user,
and nothing that spends more than the current pod ($0.59/hr). The balance was
$45.50 at 2026-12-03 01:40 JST (about 3 days of the pod).
