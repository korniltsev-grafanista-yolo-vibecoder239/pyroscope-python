#!/bin/bash
# One command: ./repro.sh [PYVER]  (default 3.12). Needs >= ~12 free cores (16-core host): 24 GIL-free threads at 1000 Hz.
# 3 runs busy-through-shutdown, 1 control run (STOP_FIRST=1: stop workers, wait 0.5 s, then shutdown), 1 ITimer pair.
D=$(cd "$(dirname "$0")" && pwd); V=${1:-3.12}; OUT=$HOME/.cache/opus-1-weights/repro006
run() { n=$1; shift; SCRIPT=tail2.py "$D/run.sh" $V $OUT/$n RATE=1000 THREADS=24 KIND=sha "$@" | grep -v EXIT=0; python3.15 "$D/analyze_tail2.py" $OUT/$n -v; }
for r in 1 2 3; do run ctimer-busy-$r TIMER=CTimer; done
run ctimer-control TIMER=CTimer STOP_FIRST=1
run itimer-busy TIMER=ITimer; run itimer-control TIMER=ITimer STOP_FIRST=1
nproc; uptime
