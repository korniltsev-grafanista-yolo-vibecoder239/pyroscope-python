#!/bin/bash
# run_tid.sh PYVER OUTDIR MODE  -- tidreuse.py in python:PYVER-slim with per-container pid_max=2000
D=$(cd "$(dirname "$0")" && pwd)
DOCKER_EXTRA="--cap-add SYS_ADMIN --security-opt systempaths=unconfined --security-opt apparmor=unconfined" \
SCRIPT=${PIDMAX:-pidmax_tidreuse.py} "$D/dockrun.sh" "$1" "$2" MODE="$3" | grep -v '^$' | tail -4
python3 "$D/analyze_tid.py" "$2"
