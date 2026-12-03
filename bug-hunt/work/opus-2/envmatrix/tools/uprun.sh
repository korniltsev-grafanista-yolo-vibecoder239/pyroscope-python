#!/bin/bash
# uprun.sh RUN_ID [SERVER_START_DELAY] : env for ingest2 (FAIL_FIRST, FAIL_CODE, DELAY, FAIL_EVERY) and workload (IMPL, TIMER, DUR, UPLOAD, NTHREADS)
RUN=$1; SD=${2:-0}; C=~/.cache/opus-2/envmatrix; W=/home/user/signal-bug-hunt/work/opus-2/envmatrix
PORT=$(python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])')
ODIR=$C/up/$RUN; rm -rf $ODIR; mkdir -p $ODIR
( sleep $SD; exec python3 $W/tools/ingest2.py $PORT $ODIR ) & SRV=$!
T0=$(date +%s.%N)
$W/docker.sh run --rm --network host -v $W/tools:/t:ro -v $C/site312:/site:ro -v $C/res:/r -e PYTHONPATH=/site \
  -e RUN_ID=$RUN -e NTHREADS=${NTHREADS:-1} -e OUT_JSON=/r/$RUN.json -e IMPL=${IMPL:-Signal} -e TIMER=${TIMER:-CTimer} -e DUR=${DUR:-20} -e RATE=${RATE:-100} -e UPLOAD=${UPLOAD:-2} -e SERVER=http://127.0.0.1:$PORT \
  python:3.12.16-slim python /t/manythreads.py > $C/res/$RUN.log 2>&1; echo "exit=$? wall $(python3 -c "import time;print(round(time.time()-$T0,1))")s"
grep -E "^configure|^shutdown|threads" $C/res/$RUN.log | tr '\n' ' '; echo; grep -E "ERROR|WARN" $C/res/$RUN.log | cut -c1-160 | sort | uniq -c | head -5
sleep 1; pkill -P $SRV 2>/dev/null; kill $SRV 2>/dev/null
python3 $W/tools/upcheck.py $C/res/$RUN.json $ODIR
