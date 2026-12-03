#!/bin/bash
# usage: run.sh [PYVER...] (default 3.10 3.12 3.14); decoded totals for small/large x freed/kept, Signal CTimer + PySpy
D=$(dirname $(realpath $0)); H=$HOME/signal-bug-hunt/artifacts/harness
for v in ${@:-3.10 3.12 3.14}; do for impl in ${IMPLS:-signal-ctimer signal-itimer pyspy}; do for cfg in "small 0" "small 1" "large 0" "large 1"; do
  set -- $cfg; o=$HOME/.cache/opus-1-resolve/003/$v-$impl-$1-$2
  PYRO_IMPL=${impl%%-*} PYRO_TIMER=${impl#*-} $H/run.sh $v $o $D/repro.py $1 $2 > $o.log 2>&1
  echo "== $v $impl size=$1 keep=$2 ($(grep snippets $o.log))"; sed -n '/totals/,$p' $o/decoded.txt | grep -v "^==" | head -4
done; done; done
