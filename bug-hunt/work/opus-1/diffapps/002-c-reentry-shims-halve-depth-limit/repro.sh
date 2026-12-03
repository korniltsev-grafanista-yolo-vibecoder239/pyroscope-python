#!/bin/bash
# usage: repro.sh [PYVER...] (default 3.11 3.12 3.13 3.14). Signal CTimer, Signal ITimer, PySpy at 100 Hz.
set -u; VERS="${*:-3.11 3.12 3.13 3.14}"
D=$(cd "$(dirname "$0")" && pwd); H=$HOME/signal-bug-hunt/artifacts/harness; OUT=${OUT:-$HOME/.cache/opus-1-diffapps/repro002}
for v in $VERS; do for cfg in "signal ctimer" "signal itimer" "pyspy ctimer"; do set -- $cfg
  o=$OUT/$v-$1-$2; mkdir -p $o
  PYRO_IMPL=$1 PYRO_TIMER=$2 PYRO_UPLOAD=10 $H/run.sh $v $o $D/deeprepr.py > $o.log 2>&1 &
done; done; wait
for v in $VERS; do for cfg in "signal ctimer" "signal itimer" "pyspy ctimer"; do set -- $cfg
  echo "== $v impl=$1 timer=$2"; python3 $D/check.py $OUT/$v-$1-$2
done; done
