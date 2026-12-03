#!/bin/bash
# One command: ./repro.sh [PYVER]  (default 3.12). Builds nativeburn.so with host gcc (loaded by the container via ctypes).
set -e; D=$(cd "$(dirname "$0")" && pwd); V=${1:-3.12}; OUT=$HOME/.cache/opus-1-weights/repro007
gcc -O1 -shared -fPIC -o "$D/nativeburn.so" "$D/nativeburn.c" -lpthread
for cfg in "TIMER=ITimer BLOCK=1" "TIMER=ITimer BLOCK=0" "TIMER=CTimer BLOCK=1"; do n=$(echo $cfg | tr ' =' '__')
  SCRIPT=native_masked.py "$D/run.sh" $V $OUT/native-$n $cfg | grep -v EXIT=0 || true
  echo "### native thread, $cfg"; python3.15 "$D/analyze.py" $OUT/native-$n -v | grep -v "^  upload"; done
for cfg in "TIMER=ITimer" "IMPL=PySpy"; do n=$(echo $cfg | tr ' =' '__')
  SCRIPT=masked.py "$D/run.sh" $V $OUT/masked-$n $cfg | grep -v EXIT=0 || true
  echo "### python thread with all signals blocked, $cfg"; python3.15 "$D/analyze.py" $OUT/masked-$n -v | grep -v "^  upload"; done
