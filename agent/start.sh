#!/usr/bin/env bash
# Run once on the GPU machine. Checks that pushing works (asks for GitHub
# credentials the first time), then leaves the runner going in the background.
REPO="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO" || exit 1
git config user.name  >/dev/null || git config user.name  "pod-runner"
git config user.email >/dev/null || git config user.email "pod-runner@users.noreply.github.com"
git config credential.helper store
export WORK="${WORK:-/workspace/pil}"
mkdir -p "$WORK/logs" results
date -u +%FT%TZ > results/heartbeat.txt
git add results && git commit -q -m "runner: hello" 
echo ">>> Testing push. If asked: Username = your GitHub name, Password = a personal access token."
if ! (git pull -q --rebase origin main && git push origin HEAD:main); then
  echo "!!! Push failed. Fix GitHub authentication and run this script again."; exit 1
fi
pkill -f "agent/watch.sh" 2>/dev/null
nohup setsid bash "$REPO/agent/watch.sh" > "$WORK/logs/watch.out" 2>&1 < /dev/null &
echo ">>> Runner started in the background (pid $!). You can close this terminal."
echo ">>> To stop it: pkill -f agent/watch.sh"
