#!/bin/bash
# run1.sh PYVER NAME [ENV=VAL ...]  -> runs tools/load.py in python:PYVER-slim with the 6efc471 wheel,
# uploads go to a fresh ingest server; prints analysis. Results under $RUNS/NAME/
set -euo pipefail
PYVER=$1; NAME=$2; shift 2
TOOLS=$(cd "$(dirname "$0")" && pwd)
ART=/home/user/signal-bug-hunt/artifacts
RUNS=${RUNS:-/home/user/signal-bug-hunt/work/opus-2/load/runs}
declare -A IMG=([3.10]=python:3.10.22-slim [3.11]=python:3.11.18-slim [3.12]=python:3.12.16-slim [3.13]=python:3.13.18-slim [3.14]=python:3.14.10-slim)
TAG=cp${PYVER/./}
WHEEL=$(ls $ART/pyroscope_io-*-$TAG-$TAG-manylinux*x86_64.whl | head -1)
OUT=$RUNS/$NAME; rm -rf "$OUT"; mkdir -p "$OUT/uploads"
PORT=$(python3 -c 'import socket;s=socket.socket();s.bind(("127.0.0.1",0));print(s.getsockname()[1])')
python3 "$TOOLS/ingest.py" $PORT "$OUT/uploads" & SRV=$!
trap "kill $SRV 2>/dev/null" EXIT
sleep 0.3
ENVARGS=(-e PORT=$PORT -e OUT=/out/result.json)
for kv in "$@"; do ENVARGS+=(-e "$kv"); export "$kv"; done
D="sudo -n setpriv --reuid=1000 --regid=1000 --groups=$(id -G | tr ' ' ','),$(getent group docker | cut -d: -f3) env HOME=$HOME PATH=$PATH docker"
SCRIPT=${SCRIPT:-load.py}
$D run --rm --network host ${CPUS:+--cpus=$CPUS} ${DOCKER_ARGS:-} -u $(id -u):$(id -g) -e HOME=/tmp -v "$TOOLS:/tools:ro" -v "$ART:/art:ro" -v "$OUT:/out" "${ENVARGS[@]}" ${IMG[$PYVER]} \
  bash -c "pip install -q --no-deps --no-warn-script-location --target /tmp/site /art/$(basename $WHEEL) >/dev/null 2>&1 && PYTHONPATH=/tmp/site python /tools/$SCRIPT" > "$OUT/stdout.txt" 2>&1 || echo "EXIT $?" >> "$OUT/stdout.txt"
sleep 0.5
tail -5 "$OUT/stdout.txt" | cut -c1-400 | grep -v '^{' || true
python3 "$TOOLS/analyze.py" "$OUT/result.json" "$OUT/uploads"
