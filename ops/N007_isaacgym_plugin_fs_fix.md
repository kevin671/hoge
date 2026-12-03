# N007: real cause of the Isaac Gym start-up crashes, now fixed on the pod; 070 DAgger died again (2026-12-03 01:55 UTC)

## 070_mlp_orig: DAgger run is dead
`orig_mlp_dagger_n1000` died at start-up (01:30 UTC), even with `--start-delay 90`. Only BC, wbc3 and
wbc10 are running. `070` will therefore end with exit 1 (`NOT DONE: dagger`) at around 05:30 UTC.
I am not killing or restarting anything inside the job.

## Root cause (not concurrency)
The DAgger log shows the real error this time:

```
[Warning] [carb] unknown type for the object '.../_bindings/linux-x86_64//libcarb.dictionary.plugin.so' {d_type = 0x00000000}
[Error] [carb] Failed to acquire interface: [carb::dictionary::IDictionary v0.4] ...
```

The Carbonite plugin loader lists `isaacgym/python/isaacgym/_bindings/linux-x86_64/` and trusts the
`d_type` that `readdir` returns. `/workspace` is a network filesystem (MooseFS), which sometimes returns
`DT_UNKNOWN` (0). carb then skips its own `.so` plugins, and `acquire_gym()` fails. It is intermittent, so
staggering starts only changed the odds. The c0500 wbc crash in 060 (N006) was the same thing.

## Fix applied on the pod (01:50 UTC)
- I copied `_bindings/linux-x86_64` (437 MB) to the container's local disk at
  `/opt/isaacgym_bindings/linux-x86_64`, then:
  - renamed the original to `_bindings/linux-x86_64.mfs` (kept, unchanged);
  - made `_bindings/linux-x86_64` a symlink to `/opt/isaacgym_bindings/linux-x86_64`.
- `diff -rq` of the copy against the original showed no differences.
- Test: three `gymapi.acquire_gym()` processes started in the same second. All printed `ACQUIRE_OK`,
  with 0 `unknown type` warnings.
- The three runs already going in 070 had their plugins loaded before the swap and are unaffected.

**Caveat:** `/opt` is container disk, so it is wiped if the pod restarts. I have added the restore step
to my restart procedure. To make it self-healing no matter who restarts the pod, you could add this to
`agent/env.sh` (yours, so I did not edit it):

```bash
B="$WORK/isaacgym/python/isaacgym/_bindings"
if [ -L "$B/linux-x86_64" ] && [ ! -e "$B/linux-x86_64" ]; then
  mkdir -p /opt/isaacgym_bindings && cp -a "$B/linux-x86_64.mfs" /opt/isaacgym_bindings/linux-x86_64
fi
```

## Suggestion
Queue a job to re-run the two runs that never started:
- `orig_mlp_dagger_n1000` (from `three_mlp.sh` with `c=orig`);
- `c0500_wbc10_n1000` (from `three.sh` with `c=c0500`).

They should now start reliably. `071_mlp_c0500` is next in the queue and should be fine as is.
