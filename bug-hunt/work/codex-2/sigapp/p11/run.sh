#!/bin/bash
# usage: run.sh asan|release PYVER [SIGNAL_TIMER]   env: SECS NTHREADS SAMPLE_RATE MODE SCRIPT
set -u
HERE=$(cd "$(dirname "$0")" && pwd); MODE_=${1}; V=${2}; TIMER=${3:-CTimer}
declare -A IMG=([3.12]=python:3.12.16-slim [3.13]=python:3.13.18-slim [3.14]=python:3.14.10-slim)
if [ "$MODE_" = asan ]; then IMAGE=pyroscope-python-asan:$V; WHEELS=$HOME/signal-bug-hunt/artifacts/asan-$V
else IMAGE=${IMG[$V]}; WHEELS=$HOME/signal-bug-hunt/artifacts/wheels-6efc471; fi
D="sudo -n setpriv --reuid=1000 --regid=1000 --groups=$(id -G | tr ' ' ','),$(getent group docker | cut -d: -f3) env HOME=$HOME docker"
$D run --rm --network none --cpus=4 --ulimit nofile=65536:65536 -e SIGNAL_TIMER=$TIMER -e SECS=${SECS:-10} -e NTHREADS=${NTHREADS:-4} -e SAMPLE_RATE=${SAMPLE_RATE:-1000} -e MODE=${MODE:-plain} \
  -e ASAN_OPTIONS=detect_leaks=0:handle_segv=0:handle_sigbus=0 -e PIP_DISABLE_PIP_VERSION_CHECK=1 -e HOME=/tmp \
  -v "$HERE":/repro:ro -v "$WHEELS":/wheels:ro "$IMAGE" \
  sh -c 'python -m pip install -q --root-user-action=ignore --no-index --find-links /wheels pyroscope-io >/dev/null 2>&1; timeout 120 python /repro/'"${SCRIPT:-subi_stress.py}"'; echo "rc=$?"'
