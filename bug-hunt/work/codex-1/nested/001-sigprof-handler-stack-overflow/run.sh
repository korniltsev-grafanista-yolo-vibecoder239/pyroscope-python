#!/bin/bash
# Usage: run.sh [PYVER=3.12] [STACK_KB=64] [DEPTHS="92 ... 76"]
# For each recursion depth, runs a 64 KiB-stack thread workload 3 times with
#   base: no profiler, CPython's own SIGPROF handler driven by ITIMER_PROF at 10 kHz (same signal frame cost)
#   prof: Signal profiler (ITimer and CTimer) at 10 kHz
# and prints exit codes (139 = SIGSEGV). Expected (no bug): prof crashes only where base crashes.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
V=${1:-3.12}; S=${2:-64}; DEPTHS=${3:-"92 91 90 89 88 87 86 85 84 83 82 81 80 79 78 77 76"}
case $V in 3.10) IMG=python:3.10.22-slim;; 3.11) IMG=python:3.11.18-slim;; 3.12) IMG=python:3.12.16-slim;; 3.13) IMG=python:3.13.18-slim;; 3.14) IMG=python:3.14.10-slim;; esac
T=cp${V/./}; WHL=$(ls /home/user/signal-bug-hunt/artifacts/wheels-6efc471/*-$T-$T-manylinux*.whl)
sudo -n setpriv --reuid=1000 --regid=1000 --groups=$(id -G | tr ' ' ','),$(getent group docker | cut -d: -f3) env HOME=$HOME PATH=$PATH \
docker run --rm -e S=$S -e DEPTHS="$DEPTHS" -v "$WHL:/whl/$(basename $WHL):ro" -v "$HERE:/s:ro" "$IMG" bash -c '
python -m pip install -q --root-user-action=ignore --no-deps --no-index /whl/*.whl >/dev/null 2>&1
for d in $DEPTHS; do r=""; for i in 1 2 3; do
  NOPROF=1 BASELINE_SIG=1 THREADS=2 timeout 60 python /s/stack.py repr $S $d 2 ITimer >/dev/null 2>&1; b=$?
  THREADS=2 timeout 60 python /s/stack.py repr $S $d 2 ITimer >/dev/null 2>&1; pi=$?
  THREADS=2 timeout 60 python /s/stack.py repr $S $d 2 CTimer >/dev/null 2>&1; pc=$?
  r="$r | base=$b itimer=$pi ctimer=$pc"; done; echo "depth=$d$r"; done'
