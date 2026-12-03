#!/bin/bash
# Usage: ./run.sh            (PYVERS="3.10 3.11 3.12 3.13 3.14" TIMERS="CTimer ITimer" SCENARIOS="exec import" to change)
# Needs: docker (via sudo setpriv wrapper below), host python3, wheels in /home/user/signal-bug-hunt/artifacts (main 6efc471).
set -u
HERE=$(cd $(dirname $0) && pwd); A=${ARTIFACTS:-/home/user/signal-bug-hunt/artifacts}
PYVERS=${PYVERS:-"3.10 3.11 3.12 3.13 3.14"}; TIMERS=${TIMERS:-"CTimer"}; SCENARIOS=${SCENARIOS:-"exec import"}
N=${N:-300}; SPIN=${SPIN:-0.005}
declare -A IMG=([3.10]=python:3.10.22-slim [3.11]=python:3.11.18-slim [3.12]=python:3.12.16-slim [3.13]=python:3.13.18-slim [3.14]=python:3.14.10-slim)
docker() { sudo -n setpriv --reuid=$(id -u) --regid=$(id -g) --groups=$(id -G | tr ' ' ','),$(getent group docker | cut -d: -f3) env HOME=$HOME PATH=$PATH docker "$@"; }
OUT=$(mktemp -d ${TMPDIR:-/tmp}/freed-code.XXXX); chmod 777 $OUT
PORT=$(python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])')
python3 $HERE/ingest.py $PORT $OUT/ingest >/dev/null 2>&1 & SRV=$!; trap "kill $SRV" EXIT; sleep 0.5
rc=0
for v in $PYVERS; do t=cp${v/./}; W=$(ls $A/pyroscope_io-1.4.0-$t-$t-manylinux*.whl | head -1)
  for tm in $TIMERS; do for sc in $SCENARIOS; do RUN=$sc-$v-$tm-$$
    docker run --rm --network host -v $HERE:/r:ro -v $A:/w:ro -e SERVER=http://127.0.0.1:$PORT -e RUN_ID=$RUN -e TIMER=$tm -e IMPL=${IMPL:-Signal} -e RATE=${RATE:-100} -e KEEP=${KEEP:-0} \
      ${IMG[$v]} sh -c "pip install -q --root-user-action=ignore --disable-pip-version-check /w/$(basename $W) && python /r/repro.py $sc $N $SPIN" > $OUT/$RUN.log 2>&1 || { echo "container failed: $OUT/$RUN.log"; tail -5 $OUT/$RUN.log; }
    sleep 1
    python3 $HERE/check.py $OUT/ingest $RUN || rc=1
  done; done
done
echo "raw uploads: $OUT/ingest"
exit $rc
