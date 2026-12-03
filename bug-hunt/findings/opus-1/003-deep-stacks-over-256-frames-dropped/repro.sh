#!/bin/bash
# usage: repro.sh [PYVER...]   (default 3.10 3.11 3.12 3.13 3.14); runs Signal(CTimer), Signal(ITimer) and PySpy
cd "$(dirname "$(realpath "$0")")"
DEPTHS=100,250,252,260,300,500
for v in ${@:-3.10 3.11 3.12 3.13 3.14}; do
  for impl in "signal ctimer" "signal itimer" "pyspy -"; do set -- $impl
    o=out/$v-$1-$2; harness/run.sh $v deep.py $o IMPL=$1 TIMER=$2 DEPTHS=$DEPTHS PHASE=1 UPLOAD_INTERVAL=2 >/dev/null
    echo "===== CPython $v impl=$1 timer=$2"; grep phase $o/workload.log | tr '\n' ' '; echo; python3 -I check.py $o $DEPTHS
  done
done
