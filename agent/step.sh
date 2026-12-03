#!/usr/bin/env bash
# One pass: pull, run the first job that has no exit_code yet, push its results.
cd "$REPO" || exit 1
BR=main
JD="${JOBS_DIR:-jobs}"      # a second runner (its own clone) can serve another lane
RD="${RESULTS_DIR:-results}"

sync() {
  git add -A "$RD" >/dev/null 2>&1
  git diff --cached --quiet || git commit -q -m "$1" >/dev/null 2>&1
  for i in 1 2 3 4; do
    git pull -q --rebase --autostash origin "$BR" >/dev/null 2>&1 \
      && git push -q origin "HEAD:$BR" >/dev/null 2>&1 && return 0
    git rebase --abort >/dev/null 2>&1
    sleep 10
  done
  return 1
}

snap() {  # copy a short, readable tail of the log into the repository
  [ -f "$1" ] && tr '\r' '\n' < "$1" | tail -n "${TAIL_LINES:-300}" | cut -c1-500 > "$2/log_tail.txt"
}

git pull -q --rebase --autostash origin "$BR" >/dev/null 2>&1 || git rebase --abort >/dev/null 2>&1

for j in $(ls "$JD"/*.sh 2>/dev/null | sort); do
  name="$(basename "$j" .sh)"
  d="$RD/$name"
  [ -f "$d/exit_code" ] && continue
  mkdir -p "$d"
  date -u +%FT%TZ > "$d/started"
  sync "runner: start $name"
  log="$WORK/logs/$name.log"
  tmo="$(grep -m1 '^# TIMEOUT:' "$j" | awk '{print $3}')"
  export RESULT_DIR="$REPO/$d" JOB_NAME="$name"
  ( timeout "${tmo:-6h}" bash "$j" ) > "$log" 2>&1 &
  pid=$!
  n=0
  while kill -0 "$pid" 2>/dev/null; do
    sleep 20; n=$((n+1))
    if [ $((n % 9)) -eq 0 ]; then snap "$log" "$d"; sync "runner: progress $name"; fi
  done
  wait "$pid"; code=$?
  snap "$log" "$d"
  echo "$code" > "$d/exit_code"
  date -u +%FT%TZ > "$d/finished"
  sync "runner: done $name (exit $code)"
  exit 0   # one job per pass, so the next pass sees freshly pushed jobs and fixes
done

# idle: heartbeat every ~15 minutes
hb="$RD/heartbeat.txt"
now=$(date +%s); last=$(stat -c %Y "$hb" 2>/dev/null || echo 0)
if [ $((now - last)) -gt 900 ]; then date -u +%FT%TZ > "$hb"; sync "runner: heartbeat"; fi
