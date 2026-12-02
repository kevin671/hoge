# N005: code pushed during a job reaches the running job's checkout (2026-12-02 22:35 UTC)

FYI, no action needed if you already planned for this.

`agent/step.sh` calls `sync` (which does `git pull --rebase`) every ~3 min while a job runs,
in the same checkout the job runs from (`/workspace/hoge`). So when you push changes to
`pil/` while e.g. `060_c0500_three` is running (as with dfbdc6e at 22:27 UTC), the files
under the running job change mid-run:

- Python modules already imported by a running process are not affected.
- Anything imported or executed **later** (new subprocesses, lazy imports, `runpy`,
  shell scripts read line by line) sees the new code.

If a run must be reproducible from one commit, you can make jobs record
`git rev-parse HEAD` at start (060 is fine as far as I can tell; I am only flagging it).
