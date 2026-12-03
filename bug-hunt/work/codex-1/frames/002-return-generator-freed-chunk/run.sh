#!/bin/bash
# Reproduces 002: unwinder reads the data-stack chunk RETURN_GENERATOR just freed (ASAN heap-use-after-free on 3.12;
# read_errors sample loss in release 3.11/3.12). usage: run.sh [asan|release|all] (default all)
set -u; cd "$(dirname "$0")"; OUT=${OUT:-$HOME/.cache/codex-1/frames/002}; mkdir -p $OUT; MODE=${1:-all}
if [ "$MODE" != release ]; then
  for t in ctimer itimer; do
    PV=3.12 DUR=40 ./asanrun.sh w chunkgen.py $t > $OUT/asan-3.12-$t.log 2>&1
    echo "asan 3.12 $t: $(grep -m1 -o 'ERROR: AddressSanitizer: [a-z-]*' $OUT/asan-3.12-$t.log) | $(grep -m1 '#0 ' $OUT/asan-3.12-$t.log | grep -o 'in [a-z_:A-Z]*') | freed by: $(grep -A3 'freed by' $OUT/asan-3.12-$t.log | grep -o '_PyThreadState_PopFrame [^ ]*\|_PyEval_EvalFrameDefault [^ ]*' | tr '\n' ' ')"
  done
  NOPROF=1 DUR=30 PV=3.12 ./asanrun.sh w chunkgen.py > $OUT/asan-3.12-noprof.log 2>&1
  echo "asan 3.12 baseline without profiler: $(grep 'exit code' $OUT/asan-3.12-noprof.log) asan_reports=$(grep -c 'ERROR: AddressSanitizer' $OUT/asan-3.12-noprof.log)"
fi
if [ "$MODE" != asan ]; then
  for v in 3.11 3.12 3.13; do
    PYRO_RATE=5000 PYRO_UPLOAD=2 EXTRA_DOCKER_ARGS="-e DUR=20 --cpus=2" timeout 200 ./runh.sh $v $OUT/rel-$v w/chunkgen_cap.py > $OUT/rel-$v.log 2>&1
    echo "release $v drops (truncated is the known 256-frame limit; read_errors is this bug): $(grep '^ *[0-9].*\[dropped' $OUT/rel-$v/decoded.txt | awk '{print $2, $4}' | tr '\n' ' ')"
  done
fi
