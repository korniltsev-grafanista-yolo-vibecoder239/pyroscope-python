#!/bin/bash
# usage: repro.sh [RUNS] (default 3). Runs entry.py at 1000 Hz on python 3.10-3.14 slim images with the
# 6efc471 wheels via ~/signal-bug-hunt/artifacts/harness/run.sh and prints every [dropped: ...] total.
set -u
D=$(cd "$(dirname "$0")" && pwd); H=$HOME/signal-bug-hunt/artifacts/harness; OUT=${OUT:-$HOME/.cache/opus-1-diffapps/repro001}
N=${1:-3}; mkdir -p $OUT
for mode in map re pycall; do for timer in ctimer itimer; do for v in 3.10 3.11 3.12 3.13 3.14; do for i in $(seq $N); do
  o=$OUT/$mode-$timer-$v-$i
  PYRO_RATE=1000 PYRO_TIMER=$timer EXTRA_DOCKER_ARGS="-e MODE=$mode -e WL_DUR=6" $H/run.sh $v $o $D/entry.py > $o.log 2>&1 &
done; done; wait; done; done
for mode in map re pycall; do for timer in ctimer itimer; do for v in 3.10 3.11 3.12 3.13 3.14; do for i in $(seq $N); do
  o=$OUT/$mode-$timer-$v-$i
  echo "$mode $timer $v run$i: $(sed -n '/== totals/,$p' $o/decoded.txt | grep -E 'dropped|grand' | sed 's/  *{}//' | tr -s ' ' | tr '\n' ';')"
done; done; done; done
