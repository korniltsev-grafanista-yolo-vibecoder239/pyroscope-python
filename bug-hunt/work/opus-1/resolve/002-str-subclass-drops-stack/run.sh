#!/bin/bash
# usage: run.sh [PYVER...] (default all 3.10-3.14); prints decoded profile totals per version/implementation
D=$(dirname $(realpath $0)); H=$HOME/signal-bug-hunt/artifacts/harness
for v in ${@:-3.10 3.11 3.12 3.13 3.14}; do for impl in signal-ctimer signal-itimer pyspy; do
  o=$HOME/.cache/opus-1-resolve/002/$v-$impl
  PYRO_IMPL=${impl%%-*} PYRO_TIMER=${impl#*-} $H/run.sh $v $o $D/repro.py > $o.log 2>&1
  echo "== $v $impl"; sed -n '/totals/,$p' $o/decoded.txt | grep -v "^==\|grand"
done; done
