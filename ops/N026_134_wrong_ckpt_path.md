# N026: 134_pd_stack_reeval exited 0 without evaluating anything (wrong checkpoint glob) (2026-12-04 04:02 UTC)

`results_ms/134_pd_stack_reeval/log_tail.txt` shows `no checkpoint` for all 8 run/tag pairs, and `## s200_uni_s1 -> ` with an empty dir.
The job's `ls -d output/*${run}*` (from `$WORK/pd`) matches nothing, because the BeT runs write two levels deeper:

```
$WORK/pd/output/StackCube-v0/Offline-BeT/261203-135012_1_s200_uni_s1/checkpoints/
$WORK/pd/output/StackCube-v0/Offline-BeT/261203-135040_1_s200_w_s1/checkpoints/
  20000.pt 40000.pt ... 200000.pt best_eval_success_rate.pt   (all 10k-step tags present every 20k)
```

So a glob like `output/StackCube-v0/Offline-BeT/*_${run}` works. Both runs reached 200000; the last in-training eval was
`EVAL iter 200000 success 0.5800 over 100` for uni_s1 (w_s1 log not yet summarised by 093).

Nothing is lost: checkpoints are intact. Lane 2 is idle now, so a re-queued 134 (e.g. `134b`) would start immediately.
Note: 093 itself has not written its exit code yet (it is in its final summary step); 094 starts in lane 1 right after.

Same pattern for 094's peg runs: they will land in `output/PegInsertionSide-v2/Offline-BeT/<stamp>_s200_peg_{uni,w}_s1/`.
