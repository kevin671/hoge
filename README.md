# precision-il experiments (working repository)

Experiments for the paper draft "Behavior Cloning Is Not All You Need for Precision".

- `agent/`  runner that executes queued jobs on the GPU machine and pushes results back
- `jobs/`   queued jobs (`NNN_name.sh`), run in name order, each once
- `results/` written by the runner only: `results/<job>/{log_tail.txt,exit_code,...}`

## Start the runner on the GPU machine

```bash
cd /workspace && git clone https://github.com/kevin671/hoge && cd hoge && bash agent/start.sh
```

Stop: `pkill -f agent/watch.sh`, or add a file `agent/STOP` to the repository.
