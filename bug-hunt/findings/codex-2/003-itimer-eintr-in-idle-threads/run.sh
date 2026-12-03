#!/bin/bash
# usage: run.sh PYVER MODE PROFILER
declare -A IMG=([3.10]=python:3.10.22-slim [3.11]=python:3.11.18-slim [3.12]=python:3.12.16-slim [3.13]=python:3.13.18-slim [3.14]=python:3.14.10-slim)
V=$1; A=$HOME/signal-bug-hunt/artifacts; W=$(ls $A/wheels-6efc471/*cp${V/./}-cp${V/./}-*.whl); D=$(dirname $(realpath $0))
sudo -n setpriv --reuid=1000 --regid=1000 --groups=$(id -G | tr ' ' ','),$(getent group docker | cut -d: -f3) env HOME=$HOME PATH=$PATH docker run --rm --network none -u $(id -u):$(id -g) -e HOME=/tmp -e FH=${FH:-1} ${EXTRA:-} \
  -v $W:/wheel/$(basename $W):ro -v $D:/w:ro ${IMG[$V]} bash -c 'pip install -q --no-index --no-deps --target /tmp/site /wheel/*.whl 2>&1 | grep -v WARNING; PYTHONPATH=/tmp/site python3 '"${PYFLAGS:-}"' /w/'"${SCRIPT:-crash.py}"' "$@"; echo "rc=$?"' bash "${@:2}"
