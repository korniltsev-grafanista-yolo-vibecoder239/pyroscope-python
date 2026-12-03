#!/bin/bash
# usage: matrix.sh OUTROOT  -> runs gt.py for every version/timer/line mode (+ PySpy last) and checks
R=${1:-$HOME/.cache/opus-1-resolve/matrix}; H=$HOME/signal-bug-hunt/artifacts/harness; D=$(dirname $(realpath $0))
for v in 3.10 3.11 3.12 3.13 3.14; do
  for impl in signal-ctimer signal-itimer pyspy; do
    for line in last first none; do
      [ $impl = pyspy ] && [ $line != last ] && continue
      o=$R/$v-$impl-$line
      PYRO_IMPL=${impl%%-*} PYRO_TIMER=${impl#*-} PYRO_LINE=$line $H/run.sh $v $o $D/gt.py /out/gt.json > $o.log 2>&1
      python3 $D/check.py $o $line > $o.check 2>&1
      echo "$v $impl $line: $(tail -1 $o.check)"
    done
  done
done
