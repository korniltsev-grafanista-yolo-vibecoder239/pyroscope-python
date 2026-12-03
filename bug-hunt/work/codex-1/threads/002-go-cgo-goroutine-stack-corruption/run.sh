#!/bin/bash
# Usage: run.sh [PY_IMAGE_VERSION] [TIMER] [RATE] [SHALLOW]
#   defaults: 3.12.16 CTimer 100 1   (SHALLOW=1: Python threads call Go Shallow(); SHALLOW= : Work() with goroutines)
# Runs go.py 4x without and 4x with the Signal profiler; prints per-mode failure counts.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
V=${1:-3.12.16} T=${2:-CTimer} R=${3:-100} SH=${4-1}
W=${WHEELS:-/home/user/signal-bug-hunt/artifacts/wheels-6efc471}
if command -v go >/dev/null; then
  (cd "$HERE" && GOCACHE=${GOCACHE:-$HOME/.cache/go-build} CGO_ENABLED=1 go build -buildmode=c-shared -o libwork.so .) || exit 1
fi  # otherwise the checked-in libwork.so (go1.x, GLIBC_2.34) is used
OUT=$(mktemp -d "${TMPDIR:-$HOME/.cache}/go-repro.XXXX")
D="sudo -n setpriv --reuid=1000 --regid=1000 --groups=$(id -G | tr ' ' ','),$(getent group docker | cut -d: -f3) env HOME=$HOME PATH=$PATH docker"
$D run --rm --cpus=3 -e SHALLOW=$SH -e ITERS=20 -e TIMER=$T -e RATE=$R -e PYV=$V -e N=4 -e SECS=${SECS:-5} \
  -v "$HERE":/g:ro -v "$W":/wheels:ro -v "$OUT":/out python:$V-slim sh /g/goloop.sh
echo "crash logs: $OUT"
