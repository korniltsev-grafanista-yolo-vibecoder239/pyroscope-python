#!/bin/bash
# usage: run.sh [PYVER...]: e.py on each version with Signal CTimer (last, first, none), Signal ITimer last, PySpy last
D=$(dirname $(realpath $0)); H=$HOME/signal-bug-hunt/artifacts/harness; mkdir -p $HOME/.cache/opus-1-resolve/e
for v in ${@:-3.10 3.11 3.12 3.13 3.14}; do for cfg in "signal-ctimer last" "signal-ctimer first" "signal-ctimer none" "signal-itimer last" "pyspy-x last"; do
  set -- $cfg; impl=$1; line=$2; o=$HOME/.cache/opus-1-resolve/e/$v-$impl-$line
  PYRO_LINE=$line PYRO_IMPL=${impl%%-*} PYRO_TIMER=${impl#*-} $H/run.sh $v $o $D/e.py > $o.log 2>&1
  echo "== $v $impl $line"; [ "$impl $line" = "signal-ctimer last" ] && grep "co_lines\|Error" $o.log
  sed -n '/totals/,$p' $o/decoded.txt | grep -v "^==\|grand"
done; done
