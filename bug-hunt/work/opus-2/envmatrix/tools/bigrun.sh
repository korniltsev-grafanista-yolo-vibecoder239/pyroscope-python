#!/bin/bash
RUN=$1; C=~/.cache/opus-2/envmatrix; W=/home/user/signal-bug-hunt/work/opus-2/envmatrix
PORT=$(python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])')
ODIR=$C/up/$RUN; rm -rf $ODIR; mkdir -p $ODIR; python3 $W/tools/ingest2.py $PORT $ODIR & SRV=$!
$W/docker.sh run --rm --network host -v $W/tools:/t:ro -v $C/site312:/site:ro -v $C/res:/r -e PYTHONPATH=/site -e RUN_ID=$RUN -e OUT_JSON=/r/$RUN.json \
  -e IMPL=${IMPL:-Signal} -e TIMER=${TIMER:-CTimer} -e K=${K:-5000} -e SLICE=${SLICE:-0.002} -e RATE=${RATE:-1000} -e UPLOAD=${UPLOAD:-2} -e SERVER=http://127.0.0.1:$PORT \
  python:3.12.16-slim python /t/bigprof.py > $C/res/$RUN.log 2>&1; echo "exit=$?"
grep -E "^configure|^shutdown" $C/res/$RUN.log | tr '\n' ' '; echo; grep -E "ERROR|WARN" $C/res/$RUN.log | cut -c1-160 | sort | uniq -c | head -5
sleep 1; kill $SRV; python3 $W/tools/bigcheck.py $C/res/$RUN.json $ODIR
