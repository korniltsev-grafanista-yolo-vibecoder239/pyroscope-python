#!/bin/bash
# usage: run.sh [PYVER...] (default 3.12). MASK=prof blocks only SIGPROF in the worker; MASK=all blocks valid_signals().
set -u
D=$(cd "$(dirname "$0")" && pwd); O=${OUT:-$HOME/.cache/opus-1-interplay/repro003}; mkdir -p $O
H=$HOME/signal-bug-hunt/artifacts/harness
for V in ${@:-3.12}; do
  for cfg in "prof ctimer signal" "prof itimer signal" "none itimer signal" "prof ctimer pyspy"; do
    set -- $cfg; n=$V-$1-$2-$3
    PYRO_IMPL=$3 PYRO_TIMER=$2 EXTRA_DOCKER_ARGS="-e MASK=$1" $H/run.sh $V $O/$n $D/mask1.py > $O/$n.log 2>&1
    echo "== $V MASK=$1 impl=$3 timer=$2"
    sed -n '/== totals/,$p' $O/$n/decoded.txt | grep -v '== totals' | cut -c1-260 | head -4
  done
done
