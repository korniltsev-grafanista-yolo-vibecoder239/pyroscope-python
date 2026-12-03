#!/bin/bash
# run.sh PYVER OUTDIR [ENV=VAL ...]  -- runs weights.py in python:PYVER-slim docker with the wheel, captures uploads
set -e
PYVER=$1; OUT=$2; shift 2
WHEELDIR=${WHEELDIR:-$HOME/signal-bug-hunt/artifacts/wheels-6efc471}
HARNESS=$HOME/signal-bug-hunt/artifacts/harness-weights
SCRIPTS=$(cd "$(dirname "$0")" && pwd)
SCRIPT=${SCRIPT:-weights.py}
declare -A IMG=([3.10]=python:3.10.22-slim [3.11]=python:3.11.18-slim [3.12]=python:3.12.16-slim [3.13]=python:3.13.18-slim [3.14]=python:3.14.10-slim)
[ -n "${IMG[$PYVER]}" ] || { echo "unknown PYVER $PYVER"; exit 2; }
rm -rf "$OUT"; mkdir -p "$OUT/uploads"
ENVARGS=(); for e in "$@"; do ENVARGS+=(-e "$e"); done
TAG=cp${PYVER/./}
WHEEL=$(ls $WHEELDIR/*-${TAG}-*manylinux*x86_64*.whl 2>/dev/null | head -1)
[ -z "$WHEEL" ] && WHEEL=$(ls $WHEELDIR/*manylinux*x86_64*.whl | head -1)
sudo -n setpriv --reuid=1000 --regid=1000 --groups=$(id -G | tr ' ' ','),$(getent group docker | cut -d: -f3) env HOME=$HOME PATH=$PATH \
 docker run --rm --network none ${DOCKER_EXTRA} -v "$WHEELDIR":/wheels:ro -v "$HARNESS":/harness:ro -v "$SCRIPTS":/work:ro -v "$OUT":/out \
  -e RESULT=/out/result.json "${ENVARGS[@]}" ${IMG[$PYVER]} bash -c "
  pip install -q --no-index --root-user-action=ignore /wheels/$(basename $WHEEL) >/dev/null 2>&1 || pip install -q --no-index /wheels/$(basename $WHEEL);
  python -u /harness/server.py 4040 /out/uploads & sleep 0.5;
  cd /work && python -u /work/$SCRIPT; echo EXIT=\$?; kill %1; chown -R 1000:1000 /out" 2>&1 | tail -20
