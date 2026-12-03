#!/bin/bash
# usage: PV=3.12|3.14 asanrun.sh DIR SCRIPT [ctimer|itimer]  (env DUR, RATE, NOPROF passed)
D=$(realpath "$1"); S=$2; PV=${PV:-3.12}; W=$(ls $HOME/signal-bug-hunt/artifacts/asan-$PV/*.whl)
sudo -n setpriv --reuid=1000 --regid=1000 --groups=$(id -G | tr ' ' ','),$(getent group docker | cut -d: -f3) env HOME=$HOME PATH=$PATH \
 docker run --rm --network none --cpus=2 --ulimit nofile=65536 -e TIMER=${3:-ctimer} -e NOPROF=${NOPROF:-} -e DUR=${DUR:-40} -e RATE=${RATE:-5000} \
  -v "$W":/wheel/$(basename "$W"):ro -v "$D":/w:ro pyroscope-python-asan:$PV bash -c '
  python3 -m pip install -q --no-index --no-deps --target /tmp/site /wheel/*.whl 2>&1 | grep -v WARNING; export PYTHONPATH=/tmp/site
  timeout -s ABRT 150 python3 /w/'"$S"'; echo "exit code $?"'
