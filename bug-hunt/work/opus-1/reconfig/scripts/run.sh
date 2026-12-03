#!/bin/bash
# run.sh PYVER OUTDIR SESSIONS  -- runs reconfig.py with the 6efc471 wheel in python:PYVER-slim, then analyze.py
D=$(cd "$(dirname "$0")" && pwd)
SCRIPT=${SCRIPT:-reconfig.py} "$D/dockrun.sh" "$1" "$2" SESSIONS="$3" DUR="${DUR:-1.5}" | grep -v '^$' | tail -5
python3 "$D/analyze.py" "$2"
