#!/bin/bash
# Reproduces 001: unwinder follows a stale cframe/entry_frame on CPython 3.11/3.12 (garbage stacks; ASAN stack-use-after-return).
# usage: run.sh [release|asan|all]   (default all). Needs local images python:3.1X-slim and pyroscope-python-asan:3.12.
set -u
cd "$(dirname "$0")"; H=$(pwd); OUT=${OUT:-$HOME/.cache/codex-1/frames/001}; mkdir -p "$OUT"
A=$HOME/signal-bug-hunt/artifacts
MODE=${1:-all}
rel() { # ver timer phases dur
  local o=$OUT/rel-$1-$2-${3//,/_}; PYRO_RATE=10000 PYRO_TIMER=$2 PYRO_UPLOAD=2 EXTRA_DOCKER_ARGS="-e CH_DUR=$4 -e CH_PHASES=$3 --cpus=3" \
    timeout 300 ./runh.sh $1 $o w/churn.py > $o.log 2>&1
  echo "release $1 $2 phases=$3: $(tail -1 $o.log) | $(python3 validate.py $o/cap | grep BAD_TOTAL)"
}
if [ "$MODE" != asan ]; then
  rel 3.12 ctimer phase_genthrow 15
  rel 3.12 itimer phase_gen 15
  rel 3.11 ctimer phase_genthrow,phase_gen,phase_crec,phase_sorted 20
  rel 3.13 ctimer phase_genthrow,phase_gen,phase_crec,phase_sorted 20   # control: expected BAD_TOTAL 0
  for v in 3.12 3.13; do  # asyncio: every stack must be rooted at <module>
    o=$OUT/aio-$v; PYRO_RATE=10000 PYRO_UPLOAD=2 EXTRA_DOCKER_ARGS="-e CH_DUR=15 --cpus=2" timeout 200 ./runh.sh $v $o w/aio.py > $o.log 2>&1
    echo "release $v asyncio: $(tail -1 $o.log) | $(python3 rootcheck.py $o/cap | grep -v '^  ' | tr '\n' ' ')"
  done
fi
if [ "$MODE" != release ]; then
  o=$OUT/asan-3.12; PYRO_RATE=5000 PYRO_TIMER=ctimer IMAGE=pyroscope-python-asan:3.12 WHEEL=$(ls $A/asan-3.12/*.whl) \
    EXTRA_DOCKER_ARGS="-e CH_DUR=25 --cpus=3 --ulimit nofile=65536" timeout 600 ./runh.sh 3.12 $o w/churn.py > $o.log 2>&1
  echo "asan 3.12 ctimer all phases: $(tail -1 $o.log) | $(grep -m1 'ERROR: AddressSanitizer' $o.log) | $(grep -m1 'located in stack' -A0 $o.log) $(grep -m1 '<== Memory access' $o.log)"
fi
