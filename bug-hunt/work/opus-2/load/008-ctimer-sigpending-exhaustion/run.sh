#!/bin/bash
# Each CTimer per-thread timer pins one entry of the per-user RLIMIT_SIGPENDING budget.
set -u
cd "$(dirname "$0")"
export RUNS=${RUNS:-$PWD/runs}
V=${PYVER:-3.12}
echo "== container default: ulimit -i = $(sudo -n setpriv --reuid=1000 --regid=1000 --groups=$(id -G | tr " " ","),$(getent group docker | cut -d: -f3) env HOME=$HOME PATH=$PATH docker run --rm python:3.12.16-slim bash -c "ulimit -i")"
for lim in 1000000 32; do
  echo "== py$V sigpending=$lim, 40 busy threads, each with its own leaf (6 s, ~150 ms CPU each)"
  DOCKER_ARGS="--ulimit sigpending=$lim:$lim" SCRIPT=sigpend.py ./run1.sh $V sp-$lim N=40 DUR=6 LOG=1 >/dev/null 2>&1
  grep -E "SigQ" runs/sp-$lim/stdout.txt; echo "  WARN lines: $(grep -c 'failed to start the timer' runs/sp-$lim/stdout.txt)"
  python3 analyze_race.py runs/sp-$lim/result.json runs/sp-$lim/uploads | cut -c1-160
done
for n in 0 150; do
  echo "== py$V sigpending=200, $n profiled threads, app queues 100 realtime signals to itself"
  DOCKER_ARGS="--ulimit sigpending=200:200" SCRIPT=sigpend.py ./run1.sh $V sprt-$n N=$n RT=100 DUR=1 >/dev/null 2>&1
  grep -E "SigQ|pthread_kill" runs/sprt-$n/stdout.txt
done
