#!/bin/sh
# Start Confitur, or bounce it if it is already running.
# This script is meant to be used by agents.
#
#   ./up.sh            start or restart on port 5000
#   PORT=8080 ./up.sh  ...on another port
#
# Listens on all interfaces so the board can be reached from another machine.
# There is no authentication: keep it on a trusted network.

set -eu
cd "$(dirname "$0")"

PORT="${PORT:-5000}"
PIDFILE=confitur.pid
LOG=confitur.log

# First run on a fresh checkout sets itself up.
if [ ! -x .venv/bin/flask ]; then
  echo "creating .venv"
  python3 -m venv .venv
  .venv/bin/pip install -q -r requirements.txt
fi

if [ -f "$PIDFILE" ]; then
  PID=$(cat "$PIDFILE")
  if kill -0 "$PID" 2>/dev/null; then
    echo "stopping pid $PID"
    kill "$PID"
    while kill -0 "$PID" 2>/dev/null; do sleep 0.1; done
  fi
  rm -f "$PIDFILE"
fi

.venv/bin/flask run --host=0.0.0.0 --port="$PORT" >>"$LOG" 2>&1 &
echo $! >"$PIDFILE"

# Don't return until it actually answers, so callers can use it right away.
i=0
while [ "$i" -lt 50 ]; do
  if curl -sf -o /dev/null "http://127.0.0.1:$PORT/"; then
    echo "confitur up on http://0.0.0.0:$PORT/ (pid $(cat "$PIDFILE"), log $LOG)"
    exit 0
  fi
  i=$((i + 1))
  sleep 0.1
done

echo "confitur failed to start — last lines of $LOG:" >&2
tail -20 "$LOG" >&2
exit 1
