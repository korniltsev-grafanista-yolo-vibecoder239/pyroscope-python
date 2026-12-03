#!/bin/bash
# Usage: run-integration.sh PYREF [go test args...]   e.g. run-integration.sh 3.14 -run 'Signal|Callbacks' -count=1
# Runs the integration suite with -profiler=signal against the ASAN image + ASAN wheel.
set -u
REF=$1; shift
WT=/home/user/.vibe/worktrees/pyroscope-python/tw/hunt-opus-2-asan
WHEEL_DIR=${WHEEL_DIR:-/home/user/signal-bug-hunt/artifacts/asan-$REF}
cd $WT/integration-test
exec sudo -n setpriv --reuid=1000 --regid=1000 --groups=$(id -G | tr ' ' ','),$(getent group docker | cut -d: -f3) \
  env HOME=$HOME PATH=/home/user/throwaway-pr285-tstate-239/go/bin:$PATH \
  PYTHON_IMAGE=pyroscope-python-asan:$REF PYTHON_VERSION=$REF PYROSCOPE_WHEEL_DIR=$WHEEL_DIR PYROSCOPE_WHEEL_GLOB='*.whl' \
  PYROSCOPE_TEST_LOG_DIR=${LOGDIR:-/home/user/.cache/opus-2/asan/logs-$REF} \
  go test -v -timeout 90m "$@" . -profiler=signal
