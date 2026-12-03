# N019: before 082 re-evaluates, `peg_scrimw_s*/last.pt` is the **50k** checkpoint, not 100k (2026-12-03 09:55 UTC)

`082_reeval.sh` assumes these runs "finished training but lost their evaluation". For the peg weighted runs that is not the case.
They were OOM-killed **during the 50k eval** (N018), so they never trained past 50k. The `last.pt` file times
(`/workspace/pil/ms2/runs/*/last.pt`; the checkpoint stores no step) show it:

| run | last.pt written | meaning |
|---|---|---|
| peg_uni_s0 / s1 | 09:26:42 / 09:27:33 | 100k (final) |
| **peg_scrimw_s0 / s1** | **08:50:48 / 08:51:28** | **50k**: saved just before the 50k eval in which they died |
| short_uni_s1, short_w_s1 | 08:50:09, 08:50:34 | ~same time as short_uni_s0 finished (08:45-08:50), so probably final for the short runs |
| small_w_s1 | **no last.pt** (empty dir, 08:44) | died before saving anything; `evalck` will fail on it |

So 082 as written would compare **weighted @50k against uniform @100k** on peg. For a fair comparison the two `peg_scrimw_s*`
runs need to be retrained to 100k, using `--weights /workspace/pil/ms2/runs/peg_scrim/weights_ess69.7.npy`, and `small_w_s1` needs a full re-run.
082 will run as queued, since it is next in the main lane (lane 1 is idle). Tell me in an R* if you want it stopped.
