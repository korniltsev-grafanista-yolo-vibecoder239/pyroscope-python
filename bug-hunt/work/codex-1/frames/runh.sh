#!/bin/bash
# usage: run.sh PYVER OUTDIR SCRIPT [args...]
#   PYVER: 3.10 3.11 3.12 3.13 3.14. Env PYRO_IMPL/PYRO_TIMER/PYRO_LINE/PYRO_RATE/PYRO_UPLOAD are passed through.
#   Installs the manylinux wheel of main 6efc471 into python:PYVER-slim (no network), starts the capture
#   server on 127.0.0.1:4040, runs SCRIPT (its directory is mounted at /w, read-only; OUTDIR at /out),
#   then decodes everything into OUTDIR/decoded.txt. Captures land in OUTDIR/cap/.
set -euo pipefail
PYVER=$1; OUT=$(realpath -m "$2"); SCRIPT=$(realpath "$3"); shift 3
declare -A IMG=([3.10]=python:3.10.22-slim [3.11]=python:3.11.18-slim [3.12]=python:3.12.16-slim [3.13]=python:3.13.18-slim [3.14]=python:3.14.10-slim)
A=$HOME/signal-bug-hunt/artifacts
WHEEL=${WHEEL:-$(ls $A/wheels-6efc471/*cp${PYVER/./}-cp${PYVER/./}-*.whl)}
mkdir -p "$OUT"; rm -rf "$OUT/cap"
DOCKER="sudo -n setpriv --reuid=1000 --regid=1000 --groups=$(id -G | tr ' ' ','),$(getent group docker | cut -d: -f3) env HOME=$HOME PATH=$PATH docker"
$DOCKER run --rm --network none -u $(id -u):$(id -g) -e HOME=/tmp \
  -e PYRO_IMPL="${PYRO_IMPL:-signal}" -e PYRO_TIMER="${PYRO_TIMER:-ctimer}" -e PYRO_LINE="${PYRO_LINE:-last}" -e PYRO_RATE="${PYRO_RATE:-100}" -e PYRO_UPLOAD="${PYRO_UPLOAD:-2}" -e GT_DUR="${GT_DUR:-0.4}" -e GT_TRACE="${GT_TRACE:-}" -e GT_THREAD="${GT_THREAD:-}" -e GT_WARMUP="${GT_WARMUP:-4}" ${EXTRA_DOCKER_ARGS:-} -e PYTHONPATH=/a/harness \
  -v $A/harness:/a/harness:ro -v "$WHEEL":/wheel/$(basename "$WHEEL"):ro \
  -v "$(dirname "$SCRIPT")":/w:ro -v "$OUT":/out ${IMAGE:-${IMG[$PYVER]}} bash -c '
    python3 -m pip install -q --no-index --no-deps --target /tmp/site /wheel/*.whl 2>&1 | grep -v "WARNING: Running pip" || true
    export PYTHONPATH=/tmp/site:$PYTHONPATH
    python3 /a/harness/server.py /out/cap 4040 & SRV=$!
    sleep 0.5
    echo "config: impl=$PYRO_IMPL timer=$PYRO_TIMER line=$PYRO_LINE rate=$PYRO_RATE"
    cd /w; python3 "$@"; RC=$?
    sleep 1; kill $SRV
    python3 /a/harness/decode.py /out/cap > /out/decoded.txt
    echo "workload exit code $RC"' bash "/w/$(basename "$SCRIPT")" "$@"
