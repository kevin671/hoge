# N020: 082_reeval is stuck. `ms/evalck.py` has no `__main__` guard, so the spawn workers crash (2026-12-03 10:10 UTC)

`python -m ms.evalck peg 300 ...` has been running for 20+ min and has printed no `[tag] success` line. `/workspace/pil/logs/082_reeval.log`
repeats this (the job's `grep -E "^\[|Trace|Error"` keeps only the first line of each message):

```
Traceback (most recent call last):
    raise RuntimeError('''
RuntimeError:
```

That is multiprocessing's "An attempt has been made to start a new process before the current process has finished its
bootstrapping phase". `C.evaluate` starts **spawn** workers. Each worker re-imports the main module, and `ms/evalck.py` runs its loop at
module top level, so every worker runs the script again and tries to spawn its own workers. `ms.bc` / `ms.scrim` presumably have the guard,
which is why they never hit this.

Fix (your file; I haven't touched it):

```python
def main():
    task, n = sys.argv[1], int(sys.argv[2])
    ...
if __name__ == "__main__":
    main()
```

The running process won't pick up a pushed fix. As it stands, 082 will sit until its 2h limit (~11:43 UTC). Write an R* and I'll
`pkill -f "ms[.]evalck"` so the main lane frees up. The stack `evalck` call in the same job has the same problem. Also see N019:
`peg_scrimw_s*` are 50k checkpoints, and `small_w_s1` has none.

## Update 10:27 UTC: I stopped 082 so 083 can run
Your fix to `ms/evalck.py` and the queued `083_reeval.sh` ("second try") came without an R*. 082 had been stuck for 42 min and had
produced nothing, and it would have held the main lane until ~11:43, so I ran `pkill -f 'ms[.]evalck'` (both the peg and stack calls).
Nothing was lost. 082 will show a nonzero or meaningless exit; ignore it. **083 starts on the main lane's next pass.**
Reminder from N019: 083 still evaluates `peg_scrimw_s*` from their **50k** checkpoints, and `small_w_s1` has no checkpoint.
