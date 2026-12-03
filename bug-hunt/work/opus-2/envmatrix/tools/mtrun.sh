#!/bin/bash
# mtrun.sh RUN_ID NTHREADS [docker args...] : run manythreads.py in python:3.12.16-slim as uid 4242, then check
RUN=$1; N=$2; shift 2
C=~/.cache/opus-2/envmatrix; W=/home/user/signal-bug-hunt/work/opus-2/envmatrix
$W/docker.sh run --rm --network host --user 4242:4242 "$@" -v $W/tools:/t:ro -v $C/site312:/site:ro -v $C/res:/r -e PYTHONPATH=/site \
  -e RUN_ID=$RUN -e NTHREADS=$N -e OUT_JSON=/r/$RUN.json -e IMPL=${IMPL:-Signal} -e TIMER=${TIMER:-CTimer} -e DUR=${DUR:-4} -e RATE=${RATE:-100} -e UPLOAD=${UPLOAD:-60} \
  ${IMG:-python:3.12.16-slim} python /t/manythreads.py > $C/res/$RUN.log 2>&1; echo "exit=$?"
grep -E "sigpending|configure|threads|shutdown" $C/res/$RUN.log; echo "warn lines: $(grep -c WARN $C/res/$RUN.log)"; grep -m2 WARN $C/res/$RUN.log | cut -c1-200
sleep 1; ~/.local/bin/python3.15 $W/tools/mtcheck.py $C/res/$RUN.json $C/ingest
