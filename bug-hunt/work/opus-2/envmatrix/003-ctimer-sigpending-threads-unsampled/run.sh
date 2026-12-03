#!/bin/bash
# Usage: ./run.sh   (N=200 DUR=12 LIMIT=64 IMG=python:3.12.16-slim; WHEEL defaults to the cp312 manylinux wheel)
# Runs manythreads.py as uid 4242 (own per-user signal count) with --ulimit sigpending=$LIMIT, CTimer then ITimer,
# plus CTimer with the default limit as control. mtcheck.py lists threads that got 0 samples.
set -u
HERE=$(cd $(dirname $0) && pwd); A=${ARTIFACTS:-/home/user/signal-bug-hunt/artifacts}
N=${N:-200}; DUR=${DUR:-12}; LIMIT=${LIMIT:-64}; IMG=${IMG:-python:3.12.16-slim}
WHEEL=${WHEEL:-pyroscope_io-1.4.0-cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.whl}
docker() { sudo -n setpriv --reuid=$(id -u) --regid=$(id -g) --groups=$(id -G | tr ' ' ','),$(getent group docker | cut -d: -f3) env HOME=$HOME PATH=$PATH docker "$@"; }
OUT=$(mktemp -d ${TMPDIR:-/tmp}/sigpend.XXXX); chmod 777 $OUT; mkdir -m 777 $OUT/site $OUT/res
docker run --rm --user $(id -u):$(id -g) -e HOME=/tmp -v $A:/w:ro -v $OUT/site:/site $IMG pip install -q --root-user-action=ignore --disable-pip-version-check --target /site /w/$WHEEL >/dev/null 2>&1
PORT=$(python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])')
python3 $HERE/ingest.py $PORT $OUT/ingest >/dev/null 2>&1 & SRV=$!; trap "kill $SRV" EXIT; sleep 0.5
rc=0
for cfg in "ctimer-limit$LIMIT CTimer --ulimit sigpending=$LIMIT" "itimer-limit$LIMIT ITimer --ulimit sigpending=$LIMIT" "ctimer-defaultlimit CTimer"; do
  set -- $cfg; RUN=$1-$$; TM=$2; shift 2
  docker run --rm --network host --user 4242:4242 "$@" -v $HERE:/t:ro -v $OUT/site:/site:ro -v $OUT/res:/r -e PYTHONPATH=/site \
    -e RUN_ID=$RUN -e NTHREADS=$N -e OUT_JSON=/r/$RUN.json -e IMPL=Signal -e TIMER=$TM -e DUR=$DUR -e SERVER=http://127.0.0.1:$PORT \
    $IMG python /t/manythreads.py > $OUT/res/$RUN.log 2>&1
  echo "== $RUN: $(grep sigpending $OUT/res/$RUN.log); $(grep -m1 '^configure' $OUT/res/$RUN.log); timer_create WARN lines: $(grep -c 'failed to start the timer' $OUT/res/$RUN.log)"
  grep -m1 'failed to start the timer' $OUT/res/$RUN.log | cut -c1-160
  sleep 1; python3 $HERE/mtcheck.py $OUT/res/$RUN.json $OUT/ingest
done
echo "logs: $OUT/res"
