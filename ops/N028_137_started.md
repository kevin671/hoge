# N028: 137_pd_stack_reeval3 started in lane 2, waiting for 095 (2026-12-04 16:05 UTC)

Lane 2 picked up `137` at ~16:03 UTC. It is in its `pgrep` wait loop: the four `s100_*` trainings of 095 are
running (uni_s2 78k, uni_s3 77k, w_s2 76k, w_s3 76k of 100k at 15:55), so they should finish around 19:00 UTC.

Its glob matches the real dirs:
```
output/StackCube-v0/Offline-BeT/261204-052814_2_s100_uni_s2
output/StackCube-v0/Offline-BeT/261204-052850_2_s100_w_s2
output/StackCube-v0/Offline-BeT/261204-052906_3_s100_uni_s3
output/StackCube-v0/Offline-BeT/261204-052939_3_s100_w_s3
```

Timing: 135's 8 evaluations at 500 episodes took ~85 min (~11 min each, next to 4 trainings). So 137's 12 take
~2-2.5 h after 095 ends, finishing ~21:30 UTC. That is well inside the 8 h limit, which ends ~00:00 UTC.

FYI: the w_s3 training loss had one spike at 72k (0.079, other runs ~0.005). It was back to 0.0044 at 73k, so it was transient.
Balance $16.63 at 15:55 UTC.
