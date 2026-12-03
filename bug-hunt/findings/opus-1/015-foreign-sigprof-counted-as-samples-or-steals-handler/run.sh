#!/bin/bash
# usage: run.sh [PYVER...]   (default 3.12). Runs the 5 configurations and prints reported CPU vs real CPU.
# Uses ~/signal-bug-hunt/artifacts/harness/run.sh (python:PYVER-slim, wheels-6efc471, no network).
set -u
D=$(cd "$(dirname "$0")" && pwd); O=${OUT:-$HOME/.cache/opus-1-interplay/repro001}
H=$HOME/signal-bug-hunt/artifacts/harness
for V in ${@:-3.12}; do
  for cfg in "none ctimer signal" "itimer_only ctimer signal" "before ctimer signal" "after ctimer signal" "itimer_only itimer signal" "before ctimer pyspy"; do
    set -- $cfg; n=$V-$1-$2-$3
    PYRO_IMPL=$3 PYRO_TIMER=$2 EXTRA_DOCKER_ARGS="-e SP=$1" $H/run.sh $V $O/$n $D/sp1.py > $O.$n.log 2>&1
    echo "$V impl=$3 timer=$2 SP=$1: $(grep MODE $O.$n.log) | pyroscope reported ns: $(grep 'grand total' $O/$n/decoded.txt | tail -1)"
  done
done
