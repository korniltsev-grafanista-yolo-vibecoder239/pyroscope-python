#!/bin/bash
# One command: ./repro.sh [PYVER]  (default 3.12). CTimer at 100 Hz with 5/15/25 ms threads, plus PySpy for 5 ms threads.
set -e; D=$(cd "$(dirname "$0")" && pwd); V=${1:-3.12}; OUT=$HOME/.cache/opus-1-weights/repro002
for ms in 5 15 25; do
  SCRIPT=churn.py "$D/run.sh" $V $OUT/ctimer-$ms TIMER=CTimer CPU_MS=$ms COUNT=$((2000/ms)) | grep -v EXIT=0 || true
  echo "### Signal CTimer, threads of $ms ms CPU"; python3.15 "$D/analyze.py" $OUT/ctimer-$ms -v | grep -v "^  upload"
done
SCRIPT=churn.py "$D/run.sh" $V $OUT/pyspy-5 IMPL=PySpy CPU_MS=5 COUNT=400 | grep -v EXIT=0 || true
echo "### PySpy, threads of 5 ms CPU"; python3.15 "$D/analyze.py" $OUT/pyspy-5 -v | grep -v "^  upload"
