#!/bin/bash
# usage: run.sh  -> CPython 3.14, Signal CTimer / ITimer / PySpy; decoded totals incl. empty-stack samples
D=$(dirname $(realpath $0)); H=$HOME/signal-bug-hunt/artifacts/harness
for impl in signal-ctimer signal-itimer pyspy; do
  o=$HOME/.cache/opus-1-resolve/004/$impl
  PYRO_IMPL=${impl%%-*} PYRO_TIMER=${impl#*-} $H/run.sh 3.14 $o $D/repro.py > $o.log 2>&1
  echo "== 3.14 $impl"; grep "cpu" $o.log; sed -n '/totals/,$p' $o/decoded.txt | grep -v "^==" | sed 's/   $/   <EMPTY STACK: sample with no locations>/' | cut -c1-230
done
