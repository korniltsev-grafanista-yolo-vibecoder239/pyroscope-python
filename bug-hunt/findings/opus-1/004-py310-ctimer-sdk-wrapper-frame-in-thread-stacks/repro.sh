#!/bin/bash
# usage: repro.sh  -- CPython 3.10 and 3.11, Signal CTimer / Signal ITimer / PySpy, one worker thread burning 1.5 s
cd "$(dirname "$(realpath "$0")")"
for v in 3.10 3.11; do
  for impl in "signal ctimer" "signal itimer" "pyspy -"; do set -- $impl
    o=out/$v-$1-$2; harness/run.sh $v threads.py $o IMPL=$1 TIMER=$2 UPLOAD_INTERVAL=5 >/dev/null
    echo "===== CPython $v impl=$1 timer=$2"; python3 -I check.py $o
  done
done
