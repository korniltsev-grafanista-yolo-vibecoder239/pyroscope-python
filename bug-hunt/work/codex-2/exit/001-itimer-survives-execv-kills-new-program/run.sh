#!/bin/bash
# usage: run.sh [PYVER(310..314)] ; runs both reproducers with ITimer (and execv_scen.py with CTimer as control)
V=${1:-312}
declare -A IMG=([310]=python:3.10.22-slim [311]=python:3.11.18-slim [312]=python:3.12.16-slim [313]=python:3.13.18-slim [314]=python:3.14.10-slim)
W=$(ls $HOME/signal-bug-hunt/artifacts/wheels-6efc471/*cp$V-cp$V*.whl)
HERE=$(cd "$(dirname "$0")" && pwd)
sudo -n setpriv --reuid=1000 --regid=1000 --groups=$(id -G | tr ' ' ','),$(getent group docker | cut -d: -f3) env HOME=$HOME PATH=$PATH \
 docker run --rm --network none -u $(id -u):$(id -g) -e HOME=/tmp -v "$W":/wheel/$(basename "$W"):ro -v "$HERE":/r:ro ${IMG[$V]} bash -c '
  python3 -m pip install -q --no-index --no-deps --target /tmp/site /wheel/*.whl >/dev/null 2>&1; export PYTHONPATH=/tmp/site
  python3 /r/execv_scen.py itimer; echo "execv_scen.py itimer: exit=$?"
  python3 /r/execv_sh.py;          echo "execv_sh.py   itimer: exit=$?"
  python3 /r/execv_scen.py ctimer; echo "execv_scen.py ctimer: exit=$?"'
