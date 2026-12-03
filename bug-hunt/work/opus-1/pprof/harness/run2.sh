#!/bin/bash
# usage: run.sh PYVER(3.10..3.14) WORKLOAD.py OUTDIR [extra env as K=V ...]
# Runs WORKLOAD.py in python:PYVER-slim with the 6efc471 wheel installed and the shared capture server
# (artifacts/harness/server.py) on localhost:4040 inside the same container. Uploads land in OUTDIR/uploads.
set -e
PYVER=$1; WL=$(realpath "$2"); OUT=$(realpath -m "$3"); shift 3
declare -A IMG=([3.10]=python:3.10.22-slim [3.11]=python:3.11.18-slim [3.12]=python:3.12.16-slim [3.13]=python:3.13.18-slim [3.14]=python:3.14.10-slim)
TAG=cp${PYVER/./}
WHEEL=$(ls ~/signal-bug-hunt/artifacts/wheels-6efc471/pyroscope_io-1.4.0-$TAG-*.whl)
mkdir -p "$OUT"; rm -rf "$OUT/uploads"; mkdir -p "$OUT/uploads"
ENVS=(); for kv in "$@"; do ENVS+=(-e "$kv"); done
D="sudo -n setpriv --reuid=1000 --regid=1000 --groups=$(id -G | tr ' ' ','),$(getent group docker | cut -d: -f3) env HOME=$HOME PATH=$PATH docker"
$D run --rm ${NET:+--network $NET} --user $(id -u):$(id -g) -e HOME=/tmp "${ENVS[@]}" \
  -v "$WHEEL":/w/$(basename $WHEEL):ro -v ~/signal-bug-hunt/artifacts/harness:/h:ro -v ~/signal-bug-hunt/work/opus-1/pprof/harness:/h2:ro \
  -v "$WL":/work/workload.py:ro -v "$(dirname $WL)":/work/dir:ro -v "$OUT":/out ${IMG[$PYVER]} bash -c '
    pip install -q --no-index --target /tmp/site /w/*.whl 2>&1 | grep -v -i "notice\|warning" || true
    if [ -n "$UPSTREAM" ]; then python3 -I /h2/proxy.py /out/uploads 4040 "$UPSTREAM" & SRV=$!; else python3 -I /h/server.py /out/uploads 4040 & SRV=$!; fi
    sleep 0.5
    cd /work && PYTHONPATH=/tmp/site timeout ${WL_TIMEOUT:-120} python3 workload.py > /out/workload.log 2>&1; echo "exit=$?" >> /out/workload.log
    sleep 0.5; kill $SRV'
echo "workload exit: $(tail -1 $OUT/workload.log)"
