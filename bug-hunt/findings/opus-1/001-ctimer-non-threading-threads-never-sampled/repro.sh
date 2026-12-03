#!/bin/bash
# One command: ./repro.sh [PYVER]   (default 3.12). Runs CTimer Signal, ITimer Signal and PySpy on the same workload.
set -e; D=$(cd "$(dirname "$0")" && pwd); V=${1:-3.12}; OUT=$HOME/.cache/opus-1-weights/repro001
for cfg in "TIMER=CTimer IMPL=Signal" "TIMER=ITimer IMPL=Signal" "TIMER=CTimer IMPL=PySpy"; do
  n=$(echo $cfg | tr ' =' '__'); SCRIPT=foreign.py "$D/run.sh" $V $OUT/$n $cfg | grep -v EXIT=0 || true
  echo "### $cfg"; python3.15 "$D/analyze.py" $OUT/$n -v | grep -v "^  upload"
done
