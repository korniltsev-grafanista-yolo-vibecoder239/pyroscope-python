#!/bin/bash
# Python code on threads not created through threading.Thread is never sampled by the CTimer (Linux default timer).
set -u
cd "$(dirname "$0")"
export RUNS=${RUNS:-$PWD/runs}
for v in ${PYVERS:-3.10 3.12 3.14}; do
  for impl in "IMPL=signal TIMER=ctimer" "IMPL=signal TIMER=itimer" "IMPL=pyspy"; do
    echo "== py$v $impl : _thread.start_new_thread worker (raw) vs threading.Thread worker (py)"
    ./run1.sh $v raw-$v-${impl// /_} $impl RATE=100 WORKERS=py:1 RAW=1 DUR=5 2>&1 | grep -E "  (py|raw|\[)"
    echo "== py$v $impl : native pthread calling into Python via ctypes callback (native) vs threading.Thread (py)"
    SCRIPT=native_thread.py ./run1.sh $v native-$v-${impl// /_} $impl DUR=5 2>&1 | grep -E "  (py|native|\[)"
  done
done
