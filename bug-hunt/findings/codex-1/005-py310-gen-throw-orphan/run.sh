#!/bin/bash
# Reproduces 003: on CPython 3.10, throw() into a yield-from/await chain leaves a window where tstate->frame is the
# delegating generator frame with f_back == NULL; the signal unwinder publishes caller-less (orphan) stacks.
# Single-threaded workloads: every stack must be rooted at <module> (rootcheck.py). Release wheels, 10 kHz.
set -u; cd "$(dirname "$0")"; OUT=${OUT:-$HOME/.cache/codex-1/frames/003}; mkdir -p $OUT
for spec in "3.10 ctimer yfthrow" "3.10 itimer yfthrow" "3.11 ctimer yfthrow" "3.14 ctimer yfthrow" "3.10 ctimer aiocancel"; do
  set -- $spec; o=$OUT/$1-$2-$3
  PYRO_RATE=10000 PYRO_TIMER=$2 PYRO_UPLOAD=2 EXTRA_DOCKER_ARGS="-e CH_DUR=15 --cpus=2" timeout 200 ./runh.sh $1 $o w/$3.py > $o.log 2>&1
  echo "release $1 $2 $3: $(tail -1 $o.log) | $(python3 rootcheck.py $o/cap | tr '\n' ' ' | tr -s ' ' | cut -c1-300)"
done
