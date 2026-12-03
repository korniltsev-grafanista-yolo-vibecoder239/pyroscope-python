#!/bin/bash
# One command: ./repro.sh [PYVER]. Single pure-python thread (main) burns 3 s CPU; Signal CTimer vs ITimer at 100..5000 Hz.
# Also runs the plain C kernel baseline (itimer.c) on the host.
D=$(cd "$(dirname "$0")" && pwd); V=${1:-3.12}; export R=$HOME/.cache/opus-1-weights/repro003; mkdir -p $R
for r in 100 1000 2000 5000; do for t in CTimer ITimer; do
  echo "== $t rate=$r"; "$D/matrix.sh" hz-$t-$r $V TIMER=$t SPEC=mainpy DUR=3 RATE=$r | grep -E "^process|^w99"
done; done
gcc -O1 -o $R/itimer "$D/itimer.c" -lpthread -lrt && for r in 100 1000 2000 5000; do $R/itimer 0 $r 1 2; $R/itimer 1 $r 1 2; done
