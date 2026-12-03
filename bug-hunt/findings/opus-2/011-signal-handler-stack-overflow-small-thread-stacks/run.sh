#!/bin/bash
# Usage: ./run.sh [PYTHON]   (default: python-build-standalone 3.12 venv with the manylinux wheel; KIND=json STACK_KB=64 RATE=5000)
# 1) calibrates the deepest json.dumps nesting depth D that a 64 KiB thread survives 3/3 times while receiving
#    ITIMER_PROF at RATE Hz handled by CPython's own signal handler (IMPL=pysignal; the fair "any signal" control),
# 2) runs at that same D, 5x each: no profiler, PySpy, pysignal, Signal+CTimer, Signal+ITimer (RATE Hz, 3 s).
set -u
HERE=$(cd $(dirname $0) && pwd)
PY=${1:-$HOME/.cache/opus-2/envmatrix/venv-pbs3.12/bin/python}
K=${KIND:-json}; S=${STACK_KB:-64}; R=${RATE:-5000}
PORT=$(python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])')
OUT=$(mktemp -d ${TMPDIR:-/tmp}/stackovf.XXXXXX); python3 $HERE/ingest.py $PORT $OUT/ingest >/dev/null 2>&1 & SRV=$!; trap "kill $SRV; rm -rf $OUT" EXIT
CFGS="none - default - pysignal - csignal - Signal CTimer Signal ITimer"
if [ -n "${SKIP_C:-}" ]; then CFGS="none - default - pysignal - Signal CTimer Signal ITimer"; else gcc -O2 -shared -fPIC $HERE/counthandler.c -o $OUT/counthandler.so || exit 2; fi
probe() { COUNTHANDLER=$OUT/counthandler.so SERVER=http://127.0.0.1:$PORT IMPL=$1 TIMER=$2 KIND=$K STACK_KB=$S DEPTH=$3 ITER=0 DUR=${4:-3} RATE=$R timeout 60 $PY $HERE/stackprobe.py > $OUT/log 2>&1; }
passes() { for i in 1 2 3; do probe pysignal - $1 2 || return 1; done; return 0; }
LO=10; HI=${HI:-5000}
while [ $((HI-LO)) -gt 1 ]; do M=$(((LO+HI)/2)); if passes $M 2>/dev/null; then LO=$M; else HI=$M; fi; done
echo "calibrated: deepest $K depth surviving CPython's own SIGPROF handler at $R Hz on a $S KiB thread: $LO"
set -- $CFGS; while [ $# -ge 2 ]; do I=$1; T=$2; shift 2; c=0
  for i in 1 2 3 4 5; do probe $I $T $LO 2>/dev/null || c=$((c+1)); done
  echo "  depth $LO  $I/$T: crashed $c/5   last: $(tail -c 300 $OUT/log | tr '\n' ' ' | grep -o "result.*\|Segmentation.*\|Fatal.*" | head -1)  $(grep -o "C handler deliveries [0-9]*" $OUT/log)"
done
