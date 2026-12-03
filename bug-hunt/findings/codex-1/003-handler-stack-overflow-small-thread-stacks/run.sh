#!/bin/bash
# Usage: run.sh [PYTHON_VERSIONS] [TIMERS]   default: "3.12.16" "CTimer ITimer"
# For each version: bisects (without the profiler) the deepest C recursion a 256 KiB thread survives,
# then runs depths just below it 5x without and 5x with the Signal profiler.
HERE=$(cd "$(dirname "$0")" && pwd)
W=${WHEELS:-/home/user/signal-bug-hunt/artifacts/wheels-6efc471}
D="sudo -n setpriv --reuid=1000 --regid=1000 --groups=$(id -G | tr ' ' ','),$(getent group docker | cut -d: -f3) env HOME=$HOME PATH=$PATH docker"
for v in ${1:-3.12.16}; do for t in ${2:-CTimer ITimer}; do
  r=10000; [ $t = ITimer ] && r=1000
  echo "### python:$v-slim $t rate=$r"
  $D run --rm --cpus=2 -e TIMER=$t -e RATE=$r -v $HERE:/h:ro -v $W:/wheels:ro python:$v-slim sh /h/inside.sh 2>&1 | grep -v '^Segmentation'
done; done
