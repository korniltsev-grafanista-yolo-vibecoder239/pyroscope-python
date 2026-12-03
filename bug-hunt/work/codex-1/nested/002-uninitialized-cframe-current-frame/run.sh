#!/bin/bash
# Usage: run.sh [PYVER=3.12] [TIMER=CTimer] [RUNS=5]   env SECS (default 10), RATE (default 10000)
# ASAN image pyroscope-python-asan:PYVER + artifacts/asan-PYVER wheel. Prints per run: exit code and the first ASAN report frames.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
V=${1:-3.12}; T=${2:-CTimer}; N=${3:-5}
WHL=$(ls /home/user/signal-bug-hunt/artifacts/asan-$V/*.whl)
sudo -n setpriv --reuid=1000 --regid=1000 --groups=$(id -G | tr ' ' ','),$(getent group docker | cut -d: -f3) env HOME=$HOME PATH=$PATH \
docker run --rm --ulimit nofile=65536:65536 -e TIMER=$T -e N=$N -e SECS=${SECS:-10} -e RATE=${RATE:-10000} -e NOPROF=${NOPROF:-0} \
  -e ASAN_OPTIONS=detect_leaks=0:handle_segv=0:handle_sigbus=0 -e PIP_DISABLE_PIP_VERSION_CHECK=1 \
  -v "$WHL:/whl/$(basename $WHL):ro" -v "$HERE:/s:ro" pyroscope-python-asan:$V bash -c '
python -m pip install -q --root-user-action=ignore --no-deps --no-index /whl/*.whl >/dev/null 2>&1
for i in $(seq $N); do timeout 300 python /s/repro.py > /tmp/o.txt 2>&1; rc=$?
  echo "run $i timer=$TIMER rc=$rc asan_reports=$(grep -c "ERROR: AddressSanitizer" /tmp/o.txt)"
  grep -m1 -A4 "ERROR: AddressSanitizer" /tmp/o.txt; grep -m1 -A3 "is located in stack of thread\|is located in" /tmp/o.txt | head -4; grep -m1 "entry_frame\|<== Memory" /tmp/o.txt
done'
