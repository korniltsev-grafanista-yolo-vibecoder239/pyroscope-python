#!/bin/bash
# Usage: run.sh asan|release [SIGNAL_TIMER]   (env SECS, NTHREADS, SAMPLE_RATE)
# asan:    image pyroscope-python-asan:3.14 + artifacts/asan-3.14 wheel -> expect ERROR: AddressSanitizer: heap-use-after-free in Resolver::resolve_stack
# release: image python:3.14.10-slim + artifacts/wheels-6efc471 manylinux wheel -> expect MISATTRIBUTED stacks
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
MODE=${1:-asan}; TIMER=${2:-CTimer}
if [ "$MODE" = asan ]; then IMAGE=pyroscope-python-asan:3.14; WHEELS=/home/user/signal-bug-hunt/artifacts/asan-3.14
else IMAGE=${IMAGE:-python:3.14.10-slim}; WHEELS=/home/user/signal-bug-hunt/artifacts/wheels-6efc471; fi
D="sudo -n setpriv --reuid=1000 --regid=1000 --groups=$(id -G | tr ' ' ','),$(getent group docker | cut -d: -f3) env HOME=$HOME docker"
$D run --rm --cpus=${CPUS:-4} --ulimit nofile=65536:65536 -e SIGNAL_TIMER=$TIMER -e SECS=${SECS:-10} -e NTHREADS=${NTHREADS:-4} -e SAMPLE_RATE=${SAMPLE_RATE:-1000} -e HASH_THREADS=${HASH_THREADS:-0} \
  -e ASAN_OPTIONS=detect_leaks=0:handle_segv=0:handle_sigbus=0${ASAN_EXTRA:-} -e PIP_DISABLE_PIP_VERSION_CHECK=1 \
  -v "$HERE":/repro:ro -v "$WHEELS":/wheels:ro "$IMAGE" \
  sh -c 'python -m pip install -q --root-user-action=ignore --no-index --find-links /wheels pyroscope-io >/dev/null 2>&1; python /repro/repro.py'
