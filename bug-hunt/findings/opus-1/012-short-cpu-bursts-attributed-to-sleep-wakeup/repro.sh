#!/bin/bash
# usage: repro.sh [PYVER...] (default 3.10 3.12 3.14). 4 threads, each loops { burn 50 us CPU in tN_work ; time.sleep(5 ms) } for 6 s.
cd "$(dirname "$(realpath "$0")")"
for v in ${@:-3.10 3.12 3.14}; do
  for impl in "signal ctimer 100" "signal ctimer 1000" "signal itimer 100" "pyspy - 100"; do set -- $impl
    o=out/$v-$1-$2-$3; harness/run.sh $v bursty.py $o NT=4 BURST_US=50 SLEEP_MS=5 IMPL=$1 TIMER=$2 RATE=$3 UPLOAD_INTERVAL=2 >/dev/null
    echo "===== CPython $v impl=$1 timer=$2 rate=$3"; python3 -I check.py $o
  done
done
