#!/bin/bash
# Usage: run.sh SCENARIO [seconds] [extra docker -e args...]
# Env: IMAGE (default pyroscope-python-asan:3.14), WHEEL_DIR (default ~/signal-bug-hunt/artifacts/asan-3.14),
#      SIGNAL_TIMER, SAMPLE_RATE, ASAN_EXTRA (appended to ASAN_OPTIONS)
set -u
HERE=$(cd "$(dirname "$0")/.." && pwd)
IMAGE=${IMAGE:-pyroscope-python-asan:3.14}
WHEEL_DIR=${WHEEL_DIR:-/home/user/signal-bug-hunt/artifacts/asan-3.14}
SCEN=$1; SECS=${2:-15}; shift; shift || true
D="sudo -n setpriv --reuid=1000 --regid=1000 --groups=$(id -G | tr ' ' ','),$(getent group docker | cut -d: -f3) env HOME=$HOME docker"
$D run --rm --cpus=4 \
  -e SIGNAL_TIMER=${SIGNAL_TIMER:-CTimer} -e SAMPLE_RATE=${SAMPLE_RATE:-1000} \
  -e NTHREADS=${NTHREADS:-} -e MEM=${MEM:-} -e DEPTH=${DEPTH:-} -e LOG=${LOG:-} -e TOP=${TOP:-25} \
  -e ASAN_OPTIONS="detect_leaks=0:handle_segv=0:handle_sigbus=0${ASAN_EXTRA:-}" \
  -e PYTHONDONTWRITEBYTECODE=1 -e PIP_DISABLE_PIP_VERSION_CHECK=1 \
  -v "$HERE":/work:ro -v "$WHEEL_DIR":/wheels:ro "$@" "$IMAGE" \
  sh -c "python -m pip install -q --root-user-action=ignore --no-index --find-links /wheels pyroscope-io >/dev/null 2>&1 || python -m pip install --no-index --find-links /wheels pyroscope-io; timeout -s ABRT ${TIMEOUT:-300} python /work/stress/stress.py $SCEN $SECS"
