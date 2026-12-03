#!/bin/bash
# usage: run.sh [PYVER...]: d.py for every version x {CTimer, ITimer} x {last, first, none} + PySpy last; one summary line each
D=$(dirname $(realpath $0)); H=$HOME/signal-bug-hunt/artifacts/harness
for v in ${@:-3.10 3.11 3.12 3.13 3.14}; do for impl in signal-ctimer signal-itimer pyspy; do for line in last first none; do
  [ $impl = pyspy ] && [ $line != last ] && continue
  o=$HOME/.cache/opus-1-resolve/d/$v-$impl-$line
  PYRO_LINE=$line PYRO_IMPL=${impl%%-*} PYRO_TIMER=${impl#*-} $H/run.sh $v $o $D/d.py /out/gt.json > $o.log 2>&1
  python3 $D/check.py $o $line > $o.check
  echo "$v $impl $line: $(grep '^BAD' $o.check | awk '{print $2, $NF}' | tr '\n' ' ') | $(tail -1 $o.check)"
done; done; done
