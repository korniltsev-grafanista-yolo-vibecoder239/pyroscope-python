#!/bin/bash
# Release wheel (artifacts/wheels-6efc471) in python:3.14.10-slim. Prints one line per configuration.
HERE=$(cd "$(dirname "$0")" && pwd)
D="sudo -n setpriv --reuid=1000 --regid=1000 --groups=$(id -G | tr ' ' ','),$(getent group docker | cut -d: -f3) env HOME=$HOME docker"
r() { $D run --rm "$@" -v $HERE:/repro:ro -v /home/user/signal-bug-hunt/artifacts/wheels-6efc471:/wheels:ro ${IMAGE:-python:3.14.10-slim} \
  sh -c 'pip install -q --root-user-action=ignore --no-index --find-links /wheels pyroscope-io 2>/dev/null; python /repro/repro.py' 2>&1 | grep -v Warn | tail -1; }
for t in ${TIMERS:-CTimer ITimer}; do
  r --cpus=2 -e SIGNAL_TIMER=$t -e MODE=tail -e SLEEP=0
  r --cpus=2 -e SIGNAL_TIMER=$t -e MODE=tail -e SLEEP=0.05
done
r --cpus=12 -e SIGNAL_TIMER=CTimer -e MODE=backlog -e NTHREADS=12 -e RATE=1000 -e SECS=3
r --cpus=12 -e SIGNAL_TIMER=CTimer -e MODE=backlog -e NTHREADS=12 -e RATE=1000 -e SECS=3 -e DRAIN_FIRST=3
