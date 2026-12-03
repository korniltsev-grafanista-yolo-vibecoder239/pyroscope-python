#!/bin/bash
# usage: minimal.sh [ctimer|itimer] [NOPROF=1 baseline]. Runs w/minimal.py in pyroscope-python-asan:3.12 with the ASAN wheel.
cd "$(dirname "$0")"
PV=${PV:-3.12}; W=$(ls $HOME/signal-bug-hunt/artifacts/asan-$PV/*.whl)
sudo -n setpriv --reuid=1000 --regid=1000 --groups=$(id -G | tr ' ' ','),$(getent group docker | cut -d: -f3) env HOME=$HOME PATH=$PATH \
 docker run --rm --network none --cpus=2 --ulimit nofile=65536 -e TIMER=${1:-ctimer} -e NOPROF=${NOPROF:-} -e DUR=${DUR:-60} \
  -v "$W":/wheel/$(basename "$W"):ro -v "$(pwd)/w":/w:ro pyroscope-python-asan:$PV bash -c '
  python3 -m pip install -q --no-index --no-deps --target /tmp/site /wheel/*.whl 2>&1 | grep -v WARNING; export PYTHONPATH=/tmp/site
  timeout -s ABRT 120 python3 /w/minimal.py; echo "exit code $?"'
