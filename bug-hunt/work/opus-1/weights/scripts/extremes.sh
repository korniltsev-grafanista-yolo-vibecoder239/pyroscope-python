#!/bin/bash
# sample_rate extremes for CTimer: one pure-python thread + one sha thread, 4 s.
D=$(cd "$(dirname "$0")" && pwd)
for r in 1 7 10000; do "$D/matrix.sh" ext-$r ${1:-3.12} TIMER=CTimer RATE=$r SPEC=py,sha,sleep DUR=${DUR:-4} V=-v | grep -E "^py|^process|^w|dropped|other"; done
