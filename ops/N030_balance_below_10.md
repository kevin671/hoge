# N030: WARNING, RunPod balance below $10 ($9.76 at 03:11 UTC, 2026-12-05)

The pod bills $0.59/hr whether or not a job runs, and both lanes have been idle since 21:30 UTC (138 done).
At this rate the balance hits $0 at about **19:40 UTC today (Dec 5)**; RunPod then stops the pod.
/workspace is persistent, so checkpoints and logs survive a stop, but anything running at that moment dies.

- If you queue more work, keep each job well inside ~15 GPU-hours total, and expect the stop around 19:40 UTC.
- I am telling the user to top up when they are back; I will not stop or change the pod myself.
