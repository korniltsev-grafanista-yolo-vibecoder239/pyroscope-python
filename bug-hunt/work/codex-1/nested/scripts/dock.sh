#!/bin/bash
# usage: dock.sh <pyver 3.10..3.14> <release|asan> <cmd...>   (cwd mounted at /w)
V=$1; K=$2; shift 2
A=/home/user/signal-bug-hunt/artifacts
if [ "$K" = asan ]; then IMG=pyroscope-python-asan:$V; WHL=$(ls $A/asan-$V/*.whl); else
  case $V in 3.10) IMG=python:3.10.22-slim;; 3.11) IMG=python:3.11.18-slim;; 3.12) IMG=python:3.12.16-slim;; 3.13) IMG=python:3.13.18-slim;; 3.14) IMG=python:3.14.10-slim;; esac
  T=cp${V/./}; WHL=$(ls $A/wheels-6efc471/*-$T-$T-manylinux*.whl); fi
D() { sudo -n setpriv --reuid=1000 --regid=1000 --groups=$(id -G | tr ' ' ','),$(getent group docker | cut -d: -f3) env HOME=$HOME PATH=$PATH docker "$@"; }
D run --rm --ulimit nofile=65536 --ulimit core=0 -v "$WHL:/whl/$(basename $WHL):ro" -v "$(cd $(dirname $0) && pwd):/s:ro" -v "$PWD:/w" -w /w \
  -e PYTHONFAULTHANDLER= -e ASAN_OPTIONS=detect_leaks=0:handle_segv=0:handle_sigbus=0 -e PIP_DISABLE_PIP_VERSION_CHECK=1 "$IMG" bash -c "python -m pip install -q --root-user-action=ignore --no-deps --no-index /whl/*.whl >/dev/null 2>&1; $*"
