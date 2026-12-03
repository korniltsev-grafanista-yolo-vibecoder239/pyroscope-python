#!/bin/bash
# hostrun.sh PYTHON RUN_ID [IMPL] [TIMER] : runs workload on host, then checks it
PY=$1; RUN=$2; IMPL=${3:-Signal}; TIMER=${4:-CTimer}
C=~/.cache/opus-2/envmatrix; T=$(dirname $(readlink -f $0))
RUN_ID=$RUN IMPL=$IMPL TIMER=$TIMER OUT_JSON=$C/res/$RUN.json SERVER=http://127.0.0.1:4041 timeout 60 $PY $T/workload.py
echo "exit=$?"
sleep 0.5
~/.local/bin/python3.15 $T/check.py $C/res/$RUN.json $C/ingest
